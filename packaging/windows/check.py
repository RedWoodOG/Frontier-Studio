"""Use a disposable extraction on a clean Windows runner."""
import json
from pathlib import Path
import os
import subprocess as sp
import sys
import tempfile
import time
from urllib.request import urlopen, Request
import zipfile

assert os.environ.get("GITHUB_ACTIONS") == "true"
import_root = Path.cwd()
sys.path.insert(0,str(import_root))
import smoke

with tempfile.TemporaryDirectory() as t:
    root = Path(t)/"Extracted with spaces"
    with zipfile.ZipFile(next(import_root.glob("frontier-studio-*-windows-x64.zip"))) as z:
        z.extractall(root)
    app = root/"Frontier-Studio-0.4.2"
    py = app/"runtime/python.exe"
    os.environ["PATH"]=os.environ["SystemRoot"]+"\\System32"
    os.environ.pop("PYTHONHOME",None)
    os.environ.pop("PYTHONPATH",None)
    sp.run([py,"-B","-c","import tkinter as t; import PIL.Image; print(t.Tcl().eval('info patchlevel')); w=t.Tk();w.withdraw();w.destroy()"],cwd=root,check=True,timeout=30)
    sp.run(["cmd.exe","/d","/c","call \"Start Frontier Studio.cmd\" --init-only"],cwd=app,stdin=sp.DEVNULL,check=True,timeout=30)
    db=app/"workbench.sqlite3"
    assert db.is_file()
    game=root/"Demo"
    game.mkdir()
    (game/"project.godot").write_text("")
    (game/"Gate.blend").write_bytes(b"fixture")
    (game/"player.gd").write_text('func go():\n    load("res://missing.png")')
    cmd=[str(py),"-B",str(app/"workbench.py"),"--db",str(db)]
    def view(v,**kwargs):
        return smoke.call("project_read",project="demo",view=v,**kwargs)
    calls=[smoke.call("inspect_existing",project="demo",root=str(game)),view("map"),
           view("assets"),view("code",query="go"),view("checks"),view("checks",query="collision")]
    survey,report,assets,code,issues,collision=map(smoke.data,smoke.exchange(cmd,calls))
    assert report["files"]==3 and assets["items"][0]["path"]=="Gate.blend"
    assert code["items"][0]["line"]==1 and issues["items"][0]["expected"]=="missing.png"
    assert "sprint" in collision["test_prompts"][0]
    (game/"missing.png").write_bytes(b"fixture")
    assert not smoke.data(smoke.exchange(cmd,[calls[0],view("checks")])[-1])["items"]
    parser=app/"architecture-core/target/release/studio-architecture.exe"
    docs=[{"path":"demo.js","language":"javascript","text":"function hello() {return 1;}"}]
    assert json.loads(sp.check_output([parser],input=json.dumps(docs).encode()))["documents"][0]["facts"]
    server=sp.Popen([py,"-B",app/"start_studio.py","--quiet"],cwd=root)
    try:
        base="http://127.0.0.1:18779"
        key=Path.home()/"AppData/Local/GameWorkbench/window19"
        for _ in range(100):
            assert server.poll() is None
            if key.exists():
                break
            time.sleep(.1)
        assert b"owner.js" in urlopen(base,timeout=5).read()
        req=Request(base+"/api",b'{"op":"connectionTest"}',
                    headers={"X-Owner":key.read_text(),"Origin":base,"Content-Type":"application/json"})
        assert json.load(urlopen(req,timeout=20))["ok"]
    finally:
        server.terminate()
        server.wait(timeout=10)
    print("PASS: launcher, Tk, Pillow, analyzer, UI service, MCP, map, assets, code, collision and refresh")

