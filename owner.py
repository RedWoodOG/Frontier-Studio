"""Owner window. Loopback only. All mutations use Workbench's ledger and maintenance core."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path as P
from contextlib import closing
from urllib.parse import urlsplit
import json, sqlite3, sys, re, tempfile, subprocess, difflib, secrets, mimetypes, threading, webbrowser
from studio_window import WindowGate
WINDOWS=WindowGate()
import studio, frontier
import tasks, maintenance as m, repair, survey
from survey import safe, digest

BASE = P(__file__).resolve().parent
def state_dir():
    import os
    if sys.platform != "linux":
        return BASE
    data = P(os.environ.get("XDG_DATA_HOME", ""))
    if not data.is_absolute():
        data = P.home() / ".local/share"
    return data / "frontier-studio"


DB = state_dir() / "workbench.sqlite3"
FILES = {}
LOCK = threading.Lock()
PORT = 18779
TOKEN = secrets.token_urlsafe(30)
URL = f"http://127.0.0.1:{PORT}"


def read(p):
    return json.loads(P(p).read_text(encoding="utf-8-sig"))


def connection():
    return sqlite3.connect(DB, timeout=40)


def link(p):
    p = safe(p)
    if not p.is_file():
        return None
    key = m.token(str(p))
    FILES[key] = p
    return "/file/" + key


def picker(folder):
    code = (
        """import tkinter as t, tkinter.filedialog as f
r=t.Tk()
r.withdraw()
r.attributes('-topmost',True)
print(f."""
        + ("askdirectory" if folder else "askopenfilename")
        + "(parent=r))"
    )
    return subprocess.check_output(
        [sys.executable if sys.platform != "win32" else str(P(sys.executable).with_name("python.exe")), "-X", "utf8", "-c", code],
        creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),
        encoding="utf8",
    ).strip()


def catalog():
    with closing(connection()) as db:
        return {
            k: json.loads(s)["title"]
            for k, s in db.execute(
                "select id,data from projects join wb03 on project=id where name='inventory'"
            )
        }


def invoke(k, a):
    op = a["op"]
    if op=="revealSource21":
        ctx=frontier.run(DB,'production_context',k,dict(route=a['route']),desktop=True)
        if not any(item['path']==a.get('path') for item in ctx['projectData'].get('assets',[])):
            raise ValueError('Select a file in the current source inventory.')
        root=safe(ctx['scope'][1])
        target=safe(root/a['path'])
        if not target.is_relative_to(root) or not target.is_file():raise ValueError('Source changed. Inspect again.')
        if sys.platform != 'win32':
            subprocess.Popen(['xdg-open', str(target.parent)])
            return True
        subprocess.Popen(['explorer.exe','/select,',str(target)])
        return True
    if op=="folderOccupied":
        path=P(a["root"])
        return path.exists() and (not path.is_dir() or next(path.iterdir(),None) is not None)
    if op=="reviewMedia":
        import hashlib
        rows=frontier.run(DB,'production_context',k,dict(route=a['route'],preview=True))['media']
        clips=[]
        for row in rows:
            path=P(row['path'])
            if path.suffix.lower() not in ('.mp4','.webm') or not path.is_file():continue
            with path.open('rb') as f:match=hashlib.file_digest(f,'sha256').hexdigest()==row.get('sha256')
            if not match:continue
            timings=[4.4,5.5,7.5] if row['sha256']=='6241a132a82fc2a84eba6d00057eccaa54c97be48a1ec1be008c0e9ec0ed9db9' else []
            clips.append(dict(row,url=link(path),timings=timings))
        return sorted(clips,key=lambda c:not c['timings'])
    if op=="connectionTest":
        calls=[("initialize",{"protocolVersion":"2025-06-18","clientInfo":{"name":"Frontier desktop","version":"0.11"},"capabilities":{}}),("notifications/initialized",{}),("tools/list",{}),("tools/call",{"name":"frontier_workspace","arguments":{"action":"status"}})]
        req=[dict(jsonrpc="2.0",method=name,params=args,**({} if i==1 else {"id":i})) for i,(name,args) in enumerate(calls)]
        result=subprocess.run([sys.executable if sys.platform != "win32" else str(P(sys.executable).with_name("python.exe")),"-B",str(BASE/"workbench.py"),"--db",str(DB),"serve"],input="".join(json.dumps(r)+chr(10) for r in req),capture_output=True,text=True,timeout=10,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),check=True)
        init,tools,status=[json.loads(s)["result"] for s in result.stdout.splitlines()]
        reply=json.loads(status["content"][0]["text"])
        if reply["args"][-1]!=str(DB.resolve()) or not any(x["name"]=="frontier_workspace" for x in tools["tools"]):raise ValueError("Database or tool mismatch.")
        return {"ok":True,"tools":len(tools["tools"])}
    if op=="frontier":
        if a.get("action")=="craft_capture" and "frame" in a.get("options",{}):
            opt=a['options']
            source=FILES.get(opt['origin'].removeprefix('/file/'))
            if not source or source.suffix.lower() not in ('.mp4','.webm'):raise ValueError("Reopen the original recording")
            opt["sourceLabel"]=str(source)+" at "+str(round(float(opt['seconds']),3))+" s (browser still)"
        return frontier.run(DB,a["action"],k,a.get("options"),desktop=True)
    if op=="register":return frontier.register(a["client"],DB,a.get("confirm"))
    if op=="signIn":
        client=a["client"]
        args={"Codex":["codex","login"],"Claude Code":["claude","auth","login"]}[client]
        import shutil
        exe=shutil.which(args[0])
        if not exe: raise ValueError("Client CLI unavailable")
        if sys.platform != 'win32':
            raise ValueError('Sign in from a terminal using ' + client + ' and retry.')
        subprocess.Popen([exe,*args[1:]],cwd=BASE,creationflags=subprocess.CREATE_NEW_CONSOLE)
        return True
    if op=="productionScenes":
        return {}
    if op=="art":
        with closing(connection()) as db:
            g=studio.library(db)[k]
            if studio.local(db,"profile",{}).get("games",{}).get(k)!=g["root"]: raise ValueError("Select the game first")
            root=P(g["root"])
            if k=="frontier":
                return dict(poster=link(BASE/"records10/design/after.jpg"),video=link(root/"work/WB03/Runs/Owner07/candidate/player/review.mp4"),caption="Wheel review · isolated candidate")
            if k=="puzzle-example":
                return dict(image=link(root/"screenshots/05 level 5 mid chain.png"),caption="Level 5 · saved screenshot")
            return {}
    if op in studio.OPS:
        return studio.call(sys.modules[__name__], k, a)
    if op == "pick":
        return picker(a.get("folder"))
    if op == "list":
        return catalog()
    if op in ("new", "adopt"):
        if k in catalog() or not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.-]*", k):
            raise ValueError("Use a new project ID without spaces")
        root = safe(a["root"])
        if any(
            P(v["root"]) == root for v in studio.library_snapshot(connection).values()
        ):
            raise ValueError(
                "That folder is already registered. Select its game from My workspace."
            )
        if not P(a["root"]).is_absolute() or (op == "adopt" and not root.is_dir()):
            raise ValueError("Enter an absolute project path" if op == "new" else "Choose an existing absolute project folder")
        if DB.resolve().is_relative_to(root):
            raise ValueError("Choose a project outside this installation")
        cfg = a["config"]
        if op == "new":
            with tempfile.TemporaryDirectory() as t:
                f = P(t) / "config.json"
                f.write_text(json.dumps(cfg))
                return m.dispatch(
                    DB,
                    "new-project",
                    k,
                    root=str(root),
                    config=str(f),
                    apply=a.get("apply"),
                )
        extra = [str(safe(x)) for x in a.get("extra", []) if x.strip()]
        if not a.get("apply"):
            inv = survey.scan(root, [], extra)
            return dict(
                adapter=inv["adapter"],
                files=len(inv["files"]),
                guidance=inv["guidance"],
                commands=inv["commands"],
                map=roles(inv),
                review=m.token([str(root), extra, inv["files"]]),
                instructions=inv["instructions"],
            )
        inv = survey.scan(root, [], extra)
        if m.token([str(root), extra, inv["files"]]) != a["apply"]:
            raise ValueError("Tree changed. Inspect again.")
        roleset = a.get("roles", {})
        if not isinstance(roleset, dict) or not all(
            isinstance(v, str) for v in roleset.values()
        ):
            raise ValueError("Check folder assignments")
        with closing(connection()) as db, db:
            db.execute("begin immediate")
            if db.execute("select id from projects where id=?", (k,)).fetchone():
                raise ValueError("Already registered")
            if any("\n" in v or "\r" in v for v in roleset.values()):
                raise ValueError("Use one line per assignment")
            case = dict(
                title=cfg["name"] or root.name,
                milestone=cfg["milestone"] or "Confirm milestone",
                scope=cfg["boundary"] or str(root),
                assignment=cfg["goal"],
                acceptance=cfg["acceptance"],
                sources=[str(root)],
                owner_map=roleset,
                experience=cfg["experience"],
                endpoint=cfg["endpoint"],
                tools=cfg["tools"],
            )
            db.execute("insert into projects values(?,?)", (k, json.dumps(case)))
            m.save(db, k, "inventory", inv)
            return dict(
                entry=m.append(
                    db, k, "evidence", dict(adopted=str(root), owner_map=roleset)
                ),
                root=str(root),
            )
    if k not in catalog():
        raise ValueError("Unknown project")
    if op == "tasks":
        with closing(connection()) as db:
            return dict(project=k,tasks=[dict(task=t,intent=r[0]["intent"],status=tasks.state(r),last=r[-1]["id"]) for t,r in reversed(tasks.history(db,k).items())])
    if op == "start":
        refs = [
            dict(path=x, note=a.get("note") or "Owner reference")
            for x in a.get("paths", [])
            if x
        ]
        return tasks.execute(DB, "task", k, intent=a["intent"], refs=refs)["task"]
    t = a.get("task")
    if op == "review":
        r = tasks.execute(DB, "task", k, task=t)
        for row in r["records"]:
            for item in (
                row.get("refs", [])
                + row.get("artifacts", [])
                + row.get("changes", [])
                + ([row["file"]] if "file" in row else [])
            ):
                if item["now"] == "matched":
                    item["url"] = link(item["path"])
        return {
            x: r[x]
            for x in (
                "records",
                "first",
                "status",
                "baseline",
                "brief",
                "instructions",
                "controls",
            )
        }
    if op == "feedback":
        d = {
            x: a.get(x)
            for x in (
                "target",
                "comparison",
                "artifact",
                "moment",
                "words",
                "keep",
                "reject",
                "next",
                "accepted",
            )
        }
        if d["accepted"] is True:
            prev = tasks.latest(tasks.execute(DB, "task", k, task=t)["records"], "pass")
            if prev["review"] == "awaiting visual review":
                raise ValueError("Missing presented capture")
        else:
            d["accepted"] = False
        return tasks.execute(DB, "task-feedback", k, t, data=d, owner=True)
    if op == "decide":
        return tasks.execute(
            DB,
            "task-decide",
            k,
            t,
            data={x: a[x] for x in ("verdict", "proposal", "reason", "ack_change")},
            owner=True,
        )
    if op == "relink":
        if a["group"] not in ["refs", "artifacts", "changes"]:
            raise ValueError("Select a recorded file")
        return tasks.execute(DB, "owner-relink", k, t, data=a, owner=True)
    if op == "launch":
        raise ValueError("No project launcher configured in the public build")
    with closing(connection()) as db:
        inv = m.get(db, k, "inventory")
        root = P(inv["root"])
        case = json.loads(
            db.execute("select data from projects where id=?", [k]).fetchone()[0]
        )
        if op == "setup":
            return dict(
                project=case,
                root=str(root),
                database=str(DB),
                adapter=inv["adapter"],
                map=case.get("owner_map") or roles(inv),
                commands=inv["commands"],
                guidance=inv["guidance"],
                instructions=inv["instructions"],
                guide=link(root / "AGENTS.md"),
                files=len(inv["files"]),
                extra=inv["extra"],
                trace=inv["trace"][:45],
            )
        if op == "corrections":
            return corrections(db, k, root, inv)
        if op == "rollback":
            c = m.get(db, k, "change-" + a["change"])
            if c.get("type") != "repair" or c.get("operations"):
                raise ValueError("Use the full maintenance planner for file operations")
            return m.dispatch(DB, "rollback", k, change=a["change"])
    if op == "repair":
        spec = a.get("spec") or {"reason": "Reviewed managed builder instructions"}
        if set(spec) - {"reason", "locations", "edits", "directories", "moves"}:
            raise ValueError("Invalid specification")
        if k in ("frontier", "puzzle-example") and any(
            spec.get(n) for n in ["edits", "directories", "moves"]
        ):
            raise ValueError(
                "Historical groups are locked. Review all dependencies in proposal-ops."
            )
        with tempfile.TemporaryDirectory() as tmp:
            p = P(tmp) / "repair.json"
            p.write_text(json.dumps(spec))
            return repair.run(DB, k, p, a.get("apply"), a.get("approval"))
    raise ValueError("Unknown action")


def roles(inv):
    r = P(inv["root"])
    paths = {
        "Active game": [
            "outputs/SampleLevel/SampleBlockout.uproject",
            "loop.project.json",
            "game.json",
            "Game",
        ],
        "Editable art": ["assets", "models", "Editable", "Art/Concept", "sounds"],
        "Runtime": ["outputs/SampleLevel/Content", "src", "Runtime", "Game/Content"],
        "Tests": [
            "outputs/SampleLevel/Source/SampleBlockout/Tests",
            "tools/test",
            "tools",
            "Scenes/Test",
            "Game/Content/Tests",
        ],
        "Builds": [
            "Builds",
            "play",
            "work/WB03/Package2",
            "outputs/SampleLevel/Saved/StagedBuilds",
        ],
        "Other projects": [],
    }
    result = {k: ", ".join(x for x in v if (r / x).exists()) for k, v in paths.items()}
    if not result["Active game"]:
        result["Active game"] = ", ".join(
            n
            for i, n, _ in inv["files"]
            if i == 0 and n.endswith((".uproject", "project.godot", ".sln"))
        )[:450]
    result["Other projects"] = ", ".join(inv["extra"])
    return result


def corrections(db, k, root, inv):
    work = tasks.controls(db, DB, k, root, False)["maintenance"]
    for item in work:
        cid = P(item["backup"]).name
        c = m.get(db, k, "change-" + cid)
        item.update(
            id=cid,
            directories=c.get("directories", []),
            diffs=c.get("diffs", {}),
            reason=c.get("spec", {}).get("reason", "Managed setup instructions"),
            undo=c["type"] == "repair"
            and not c.get("operations")
            and all((root / n).is_dir() for n in c.get("directories", []))
            and item["status"].endswith("hashes match"),
        )
        old = P(item["backup"]) / "AGENTS.md"
        if not item["diffs"] and old.exists():
            h = item["after"]["AGENTS.md"]
            new = next(
                (
                    p
                    for p in [
                        root / "AGENTS.md",
                        *[P(x["backup"]) / "AGENTS.md" for x in work],
                    ]
                    if p.is_file() and digest(p) == h
                ),
                None,
            )
            if new:
                item["diffs"] = {
                    "AGENTS.md": "".join(
                        difflib.unified_diff(
                            old.read_text(encoding="utf-8-sig").splitlines(True),
                            new.read_text(encoding="utf-8-sig").splitlines(True),
                        )
                    )
                }
    plan = BASE / "records05" / (k + "-comparison.json")
    items = []
    if plan.exists():
        items = read(plan)["after"]["items"]
        for x in items:
            for field in ["from", "to", "path"]:
                if x.get(field):
                    x[field + "_exists"] = (root / x[field]).exists()
            if (
                x["kind"] == "edit"
                and x.get("path_exists")
                and x["path"].endswith(".cpp")
            ):
                x["references"] = [
                    f"{i} {v}"
                    for i, v in enumerate(
                        (root / x["path"]).read_text(encoding="utf-8-sig").splitlines(),
                        1,
                    )
                    if "#include" in v and "SampleLevel" in v
                ]
    packaging = {}
    if k == "puzzle-example":
        for version, row in read(BASE / "records05/verified.json").items():
            folder = root / "play" / version
            manifest = folder / "SHA256SUMS.txt"
            text = (
                manifest.read_text(encoding="utf-8-sig") if manifest.is_file() else ""
            )
            packaging[str(manifest)] = dict(
                before=(
                    BASE / "backups/packaging05" / version / "SHA256SUMS.txt"
                ).read_text(encoding="utf-8-sig"),
                after=text,
                verified={
                    name: (
                        (folder / name).is_file()
                        and digest(folder / name) == sha
                        and sha + "  " + name in text
                    )
                    for name, sha in row["add"].items()
                },
            )
        packaging["guide"] = dict(
            path=str(root / "docs/PACKAGING.md"),
            exists=(root / "docs/PACKAGING.md").exists(),
            references=[
                f"{i} {line}"
                for i, line in enumerate(
                    (root / "README.md").read_text(encoding="utf-8-sig").splitlines(), 1
                )
                if "docs/PACKAGING.md" in line
            ]
            if (root / "README.md").is_file()
            else [],
        )
    return dict(
        packaging=packaging or None,
        findings=inv["findings"],
        trace=inv["trace"],
        history=work,
        items=items,
        root=str(root),
        plan=link(plan),
        guide=m.revise(k, inv, DB)[2],
    )


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, value, kind="application/json", code=200):
        raw = value if isinstance(value, bytes) else json.dumps(value).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'",
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def valid(self):
        return (
            self.headers.get("Host") == URL[7:]
            and self.headers.get("Origin", URL) == URL
        )

    def do_POST(self):
        if (
            not self.valid()
            or self.path != "/api"
            or self.headers.get("X-Owner") != TOKEN
        ):
            return self.send_error(403)
        try:
            length = int(self.headers["Content-Length"])
            if not 0 < length < 12000000:
                raise ValueError("Invalid request length")
            a = json.loads(self.rfile.read(length))
            if a.get('op')=='activate21':
                return self.send(activate(a.get('route','/')))
            if a.get('op')=='window21':
                return self.send(dict(route=WINDOWS.heartbeat(a['client'],a.get('closing') is True)))
            with LOCK:
                result = invoke(a.get("project", ""), a)
            self.send(result)
        except Exception as e:
            self.send(dict(error=str(e) or type(e).__name__), code=400)

    def do_GET(self):
        if not self.valid():
            return self.send_error(403)
        p = urlsplit(self.path).path
        if p in ("/", "/owner.js", "/owner.css", "/studio.js", "/studio.css","/frontier.js","/frontier.css","/craft.js","/craft.css","/studio11.css","/studio11.js","/architecture.js","/architecture.css","/guided.js","/guided.css","/mark.svg"):
            f = BASE / ("owner.html" if p == "/" else p[1:])
            return self.send(
                f.read_bytes(),
                {".html": "text/html", ".js": "text/javascript",".svg":"image/svg+xml", ".css": "text/css"}[
                    f.suffix
                ],
            )
        if p == "/ping":
            return self.send("workbench-owner-19")
        if p.startswith("/craft-image/") and self.path.endswith("?"+TOKEN):
            with closing(connection()) as db:
                if not db.execute("SELECT 1 FROM sqlite_master WHERE name='craft_events'").fetchone():return self.send_error(404)
                row=db.execute("SELECT e.project,e.body,c.still FROM craft_events c JOIN entries e ON e.id=c.entry WHERE c.entry=? AND c.still IS NOT NULL",(p[13:],)).fetchone()
                if row and studio.local(db,'profile',{}).get('games',{}).get(row[0])==m.get(db,row[0],'inventory')['root']:
                    return self.send(row[2],json.loads(row[1])['craft']['mime'])
                return self.send_error(404)
        if not p.startswith("/file/") or not self.path.endswith("?" + TOKEN):
            return self.send_error(403)
        f = FILES.get(p[6:])
        if not f or not safe(f).is_file():
            return self.send_error(404)
        n = f.stat().st_size
        start, end = 0, n - 1
        rg = self.headers.get("Range")
        if rg:
            hit = re.fullmatch(r"bytes=(\d+)-(\d*)", rg)
            if not hit:
                return self.send_error(416)
            start = int(hit[1])
            if hit[2]:
                end = min(end, int(hit[2]))
            if start > end:
                return self.send_error(416)
        mime = mimetypes.guess_type(f.name)[0] or ""
        if mime not in [
            "image/jpeg",
            "image/png",
            "image/webp",
            "image/gif",
            "video/mp4",
            "video/webm",
            "audio/wav",
            "audio/mpeg",
        ]:
            mime = "text/plain; charset=utf-8"
        self.send_response(206 if rg else 200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Security-Policy", "sandbox")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("Accept-Ranges", "bytes")
        if rg:
            self.send_header("Content-Range", f"bytes {start}-{end}/{n}")
        size = end - start + 1
        self.send_header("Content-Length", str(size))
        self.end_headers()
        try:
            with f.open("rb") as stream:
                stream.seek(start)
                while size:
                    block = stream.read(min(262144, size))
                    if not block:
                        break
                    self.wfile.write(block)
                    size -= len(block)
        except (ConnectionError, OSError):
            pass


def window_route():
    from urllib.parse import urlencode
    if "--task" in sys.argv:
        project=sys.argv[sys.argv.index("--project")+1] if "--project" in sys.argv else "frontier"
        return "/?"+urlencode({"project":project,"task":int(sys.argv[sys.argv.index("--task")+1])})
    selected = sys.argv[sys.argv.index("--plan")+1] if "--plan" in sys.argv else None
    return ("/?"+urlencode({"arch":selected,"area":"Systems","system":"Travel"}) if selected else "/?arch=frontier" if "--architecture" in sys.argv else "/?report=frontier&inspect=Builds" if "--inspect" in sys.argv else "/?report=frontier" if "--notes" in sys.argv else "/?project=frontier&task=66" if "--frontier" in sys.argv else "/?panel=setup" if "--onboard" in sys.argv else "/")

def activate(route):
    if not isinstance(route,str) or len(route)>2048 or (route!='/' and not route.startswith('/?')) or '#' in route or any(ord(i)<32 for i in route):
        raise ValueError('Invalid Studio route')
    return dict(status=WINDOWS.request(route,launch_window))

def launch_window(route):
    address=URL+route+'#'+TOKEN
    edge = P("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
    if edge.exists():
        subprocess.Popen([str(edge), "--app=" + address, "--window-size=1450,980"])
    else:
        if not webbrowser.open(address):
            raise RuntimeError('Cannot open the default browser')


class StudioServer(ThreadingHTTPServer):
    request_queue_size=32
    def server_bind(self):
        if sys.platform=='win32':
            import socket
            self.allow_reuse_address=False
            self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()

def serve():
    global TOKEN
    from urllib.request import urlopen, Request

    session = (state_dir() / "window.key" if sys.platform == "linux"
               else P.home() / "AppData/Local/GameWorkbench/window19")
    session.parent.mkdir(mode=0o700,exist_ok=True,parents=True)
    try:
        server = StudioServer(("127.0.0.1", PORT), Handler)
    except OSError:
        if json.load(urlopen(URL + "/ping", timeout=2)) != "workbench-owner-19":
            raise
        if "--quiet" not in sys.argv:
            import time
            from urllib.error import HTTPError
            # The server may have bound its port just before writing the session key.
            for attempt in range(4):
                try:
                    req=Request(URL+"/api",json.dumps(dict(op='activate21',route=window_route())).encode(),
                                headers={"Content-Type":"application/json","X-Owner":session.read_text()})
                    with urlopen(req,timeout=5) as res:
                        result=json.load(res)
                    if result['status']=='reused':
                        print("Studio is already open or starting.")
                    break
                except (FileNotFoundError,HTTPError):
                    if attempt==3:raise
                    time.sleep(.15)
        return
    if sys.platform == "linux":
        import os
        fd = os.open(session, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as stream:
            os.fchmod(fd, 0o600)
            stream.write(TOKEN)
    else:
        session.write_text(TOKEN)
    if "--quiet" not in sys.argv:
        activate(window_route())
    server.serve_forever()


if __name__ == "__main__":
    serve()

