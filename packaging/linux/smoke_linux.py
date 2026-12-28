"""Exercise the installed package under a fresh non-root account."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess as sp
import tempfile
import time
from urllib.request import Request, urlopen

assert os.getuid() != 0
app = Path("/usr/lib/frontier-studio")
with tempfile.TemporaryDirectory() as tmp:
    os.chdir(tmp)
    data = Path(tmp) / "game data"
    os.environ["XDG_DATA_HOME"] = str(data)
    state = data / "frontier-studio"
    sp.check_call(["frontier-studio", "--init-only"])
    sp.check_call(["frontier-studio", "--cli", "--help"], stdout=sp.DEVNULL)
    assert (state / "workbench.sqlite3").is_file()
    assert not (app / "workbench.sqlite3").exists()
    assert not os.access(app, os.W_OK)
    game = Path(tmp) / "demo"
    game.mkdir()
    (game/"project.godot").write_text("")
    (game/"gate.gd").write_text('func collide():\n    load("res://missing.png")')
    def cli(*args):
        return json.loads(sp.check_output(["frontier-studio", "--cli", *args]))
    cli("inspect-existing","demo",str(game))
    assert cli("read","demo","checks")["items"][0]["expected"]=="missing.png"
    assert cli("read","demo","code","--query","collide")["items"][0]["line"]==1
    docs = [{"language":"javascript","path":"demo.js","text":"function hello() { return 3; }"}]
    result = json.loads(sp.check_output([app / "architecture-core/target/release/studio-architecture"],
                                        input=json.dumps(docs).encode()))
    assert result["documents"][0]["facts"] and not result["documents"][0]["partial"]
    base = "http://127.0.0.1:18779"
    for turn in range(2):
        server = sp.Popen(["frontier-studio", "--quiet"])
        try:
            for _ in range(100):
                assert server.poll() is None
                try:
                    if (state/"window.key").exists() and json.load(urlopen(base+"/ping", timeout=1)):
                        break
                except OSError:
                    pass
                time.sleep(.1)
            else:
                raise RuntimeError("Server did not start")
            key = state / "window.key"
            assert not key.stat().st_mode & 0o077
            def api(op, **args):
                return json.load(urlopen(Request(base+"/api", json.dumps(dict(op=op, **args)).encode(),
                    headers={"X-Owner":key.read_text(),"Origin":base,"Content-Type":"application/json"}),timeout=15))
            assert b'owner.js' in urlopen(base).read()
            assert urlopen(base+"/studio.js").status == 200
            assert api("connectionTest")["ok"]
            if turn:
                assert api("workspace")["profile"]["name"] == "Studio test"
            else:
                assert "games" in api("workspace")
                api("profile",name="Studio test",brand="Frontier",style="Guided",games={},preferences="",share=False)
        finally:
            server.terminate()
            server.wait(timeout=10)
    print("PASS: unprivileged launch, XDG state, UI, MCP, Rust parser and profile persistence")
