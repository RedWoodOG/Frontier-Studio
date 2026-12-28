"""Local, escaped owner review export. No server or embedded credentials."""

import html, json, sqlite3
from pathlib import Path
from contextlib import closing
import play
from maintenance import dispatch, append
from survey import digest, safe


def attach(db, key, source):
    src = safe(source)
    if src.resolve() == Path(db).resolve() or not src.is_file():
        raise ValueError("Choose an existing trial database")
    with closing(sqlite3.connect(src.as_uri() + "?mode=ro", uri=True)) as test:
        row = test.execute(
            "SELECT body,id FROM entries JOIN play_events ON entry=id WHERE project=? AND json_extract(body,'$.event')='deliver' ORDER BY id DESC LIMIT 1",
            (key,),
        ).fetchone()
        if not row:
            raise ValueError("Trial has no candidate")
        item = json.loads(row[0])
        first = test.execute(
            "SELECT body FROM entries JOIN play_events ON entry=id WHERE project=? AND json_extract(body,'$.event')='continue-game' ORDER BY id DESC LIMIT 1",
            (key,),
        ).fetchone()
    ctx = play.event(db, "play", key)
    if ctx["request"]["intent"] != json.loads(first[0])["intent"]:
        raise ValueError("Mismatched request")
    if digest(safe(item["executable"])) != item["sha256"]:
        raise ValueError("Build changed since handoff")
    for cap in item["captures"]:
        if cap["sha256"] and digest(safe(cap["path"])) != cap["sha256"]:
            raise ValueError("Evidence changed")
    item.update(
        event="preview",
        source=str(src),
        trial_entry=row[1],
        creative="Builder trial only. Owner approval outstanding.",
    )
    with closing(sqlite3.connect(db)) as con, con:
        n = append(con, key, "evidence", item, ctx["request"]["id"])
        con.execute("insert into play_events values(?)", (n,))
        append(con, key, "handoff", dict(next=item["next"], preview=n), n)
    return dict(preview=n, source=source)


def export(db, key, out):
    ctx = play.event(db, "play", key)
    inv = dispatch(db, "read", key, view="inventory", limit=0)
    esc = lambda x: html.escape(str(x))

    def link(file, label):
        return (
            '<a href="'
            + esc(Path(file).absolute().as_uri())
            + '">'
            + esc(label)
            + "</a>"
        )

    page = [
        """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Game Workbench • Review</title><style>
body{margin:4vw auto;padding:0 4vw;max-width:980px;background:#f6f4ec;color:#192f32;font:17px/1.55 system-ui}h1{font:52px Georgia;margin:12px 0}h2{border-top:1px solid #b1bdb8;padding-top:20px;margin-top:38px}h3{margin-bottom:3px}small,a{color:#076e63}code,pre{font:14px/1.45 Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere}pre{background:#e3e8df;padding:16px}img,video{width:100%;max-height:580px;object-fit:contain;background:#152d33}summary{cursor:pointer}p,li{overflow-wrap:anywhere}</style>""",
        "<small>GAME WORKBENCH &nbsp; / &nbsp; 0.4 &nbsp; / &nbsp; LOCAL REVIEW</small><h1>"
        + esc(key)
        + "</h1>",
        "<p>"
        + link(Path(inv["root"]) / "AGENTS.md", "Project instructions")
        + " · "
        + link(inv["root"], "Open project")
        + "</p>",
    ]

    def h(t):
        page.append("<h2>" + esc(t) + "</h2>")

    def p(t):
        page.append("<p>" + esc(t) + "</p>")

    def command(t):
        page.append(
            "<pre>"
            + esc(
                'python "'
                + str(Path(__file__).with_name("workbench.py"))
                + '" --db "'
                + str(Path(db).absolute())
                + '" '
                + t
            )
            + "</pre>"
        )

    req = ctx["request"] or {}
    p(req.get("intent", ctx["milestone"]))
    for r in req.get("references", []):
        page.append("<p>" + link(r["path"], r["note"]) + "</p>")
    p("Milestone • " + str(ctx["milestone"]))
    p("Release boundary • " + str(ctx["finish"]))
    proposal = ctx.get("proposal")
    if proposal:
        h("What will change in play")
        for field in ("player", "response", "check", "options"):
            if proposal.get(field):
                p(proposal[field])
        if ctx["decision"]:
            p(ctx["decision"])
        elif ctx["stage"] == "propose":
            p(
                "Awaiting the owner. To approve this direction, run the command below. Use reject to decline it."
            )
            command(
                f'decide {key} {proposal["id"]} approve "Explain the scope here" --owner'
            )
        else:
            p("Trial only. No owner approval recorded.")
    for c in reversed(ctx["history"]):
        if c["event"] not in ["deliver", "preview"]:
            continue
        h(c["build"] + " · " + c["creative"])
        exe = Path(c["executable"])
        page.append(
            link(exe, "Open playable build")
            if exe.suffix.lower() in (".html", ".htm")
            else link(
                exe.parent, "Build location · follow the launch instructions below"
            )
        )
        p(c["launch"])
        p(c["result"])
        p(c["visual_status"])
        for cap in c["captures"]:
            url = esc(Path(cap["path"]).as_uri())
            if cap["sha256"] and cap["kind"] == "screenshot":
                page.append(
                    '<img loading="lazy" src="'
                    + url
                    + '" alt="'
                    + esc(cap["look"])
                    + '">'
                )
            if cap["sha256"] and cap["kind"] == "video":
                page.append(
                    '<video controls preload="metadata" src="' + url + '"></video>'
                )
            page.append(link(cap["path"], cap["look"]))
            p(
                " · ".join(
                    cap[x] for x in ["scene", "camera", "settings", "presentation"]
                )
            )
        p("Next • " + c["next"])
        command(f'feedback {key} {c["id"]} "Describe what should change in play"')
    h("Current project map")
    p(
        str(len(inv["files"]))
        + " paths inventoried. "
        + str(len(inv["skipped"]))
        + " boundaries and skips. Folder-only classifications are inferred."
    )
    for name, role in inv["roots"][:12]:
        page.append("<div>" + link(name, name) + " · " + esc(role) + "</div>")
    command(f"read {key} inventory --limit 0")
    for f in inv["findings"]:
        page.append("<h3>" + esc(f["id"] + " · " + f["status"]) + "</h3>")
        p(f["path"])
        p(f["impact"])
        p(f["correction"])
        p(f["verify"])
    h("Pass history")
    for e in reversed(ctx["history"]):
        page.append(
            "<details><summary>"
            + esc(
                str(e["id"])
                + " • "
                + e["event"]
                + " • "
                + e["created"]
                + (" • superseded" if e.get("superseded") else "")
            )
            + "</summary><pre>"
            + esc(json.dumps(e, indent=2, ensure_ascii=False))
            + "</pre></details>"
        )
    with Path(out).open("x", encoding="utf8") as f:
        f.write("\n".join(page))
    return dict(report=str(Path(out).absolute()))

