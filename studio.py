"""Personal workspace and non-destructive project checkups for Game Workbench."""

import json, re, getpass
from pathlib import Path
from datetime import datetime, timezone
from contextlib import closing
import maintenance as m, production, survey, tasks

OPS = {
    "inspectionResult","inspectionStatus","inspectFiles",
    "workspace",
    "profile",
    "scan",
    "scanResult",
    "directoryPreview",
    "disposition",
    "fixPreview",
    "fixApply",
    "discover",
    "activity",
    "draft",
}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def account():
    return m.token([str(Path.home()), getpass.getuser()])


def local(db, key, default=None):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='studio'").fetchone():
        return default
    r = db.execute(
        "SELECT body FROM studio WHERE account=? AND name=?", (account(), key)
    ).fetchone()
    return json.loads(r[0]) if r else default


def store(db, key, body):
    db.execute(
        "CREATE TABLE IF NOT EXISTS studio(account TEXT,name TEXT,body TEXT,PRIMARY KEY(account,name))"
    )
    db.execute(
        "INSERT OR REPLACE INTO studio VALUES (?,?,?)",
        (account(), key, json.dumps(body)),
    )


def library_snapshot(connection):
    with closing(connection()) as db:
        return library(db)


def library(db):
    out = {}
    hasTasks = db.execute(
        "select 1 from sqlite_master where name='task_events'"
    ).fetchone()
    for k, c, s in db.execute(
        "select id,data,body from projects join wb03 on project=id where name='inventory' order by id"
    ):
        d = json.loads(s)
        case = json.loads(c)
        history = tasks.history(db, k) if hasTasks else {}
        rows = [
            dict(
                id=t,
                intent=events[0]["intent"],
                state=tasks.state(events),
                entry=events[-1]["id"],
                date=events[-1]["created"],
            )
            for t, events in history.items()
        ]
        rows.sort(key=lambda x: -x["entry"])
        out[k] = dict(
            id=k,
            name=case["title"],
            root=d["root"],
            extra=d["extra"],
            adapter=d["adapter"],
            available=Path(d["root"]).is_dir(),
            count=len(d["files"]),
            milestone=case["milestone"],
            tasks=rows,
            scan=local(db, "summary/" + k),
            roots=[a for a, b in d["roots"] if "production candidate" in b][:4],
            last=db.execute(
                "select max(id) from entries where project=?", [k]
            ).fetchone()[0],
        )
    return out


def folder_search(folder):
    base = survey.safe(folder)
    if not base.is_dir() or not Path(folder).is_absolute() or base == Path(base.anchor):
        raise ValueError("Choose a games folder, not a whole drive.")
    markers = re.compile(
        r"(\.uproject$|^project\.godot$|^loop\.project\.json$|^game\.json$|^projectversion\.txt$)",
        re.I,
    )
    stack = [(base, 0)]
    found = []
    seen = 0
    skipped = 0
    while stack and seen < 3500:
        p, depth = stack.pop()
        seen += 1
        try:
            for x in p.iterdir():
                if survey.link(x) or x.name.lower() in survey.SKIP | {
                    "migration",
                    "work",
                    "build",
                    "builds",
                    "archive",
                    "saved",
                    "content",
                    "assets",
                    "binaries",
                    "venv",
                    "dist",
                    "backups",
                }:
                    continue
                if x.is_dir() and depth < 4:
                    stack.append((x, depth + 1))
                elif x.is_file() and markers.search(x.name):
                    root = p.parent if x.name.lower() == "projectversion.txt" else p
                    found.append(dict(path=str(x), root=str(root)))
        except OSError:
            skipped += 1
    return dict(found=found, visited=seen, partial=bool(stack), skipped=skipped)


def live_scan(owner, key):
    with closing(owner.connection()) as db:
        old = m.get(db, key, "inventory")
    root = survey.safe(old["root"])
    if not root.is_dir():
        raise ValueError("Project folder is offline. Reconnect it before scanning.")
    d = survey.scan(root, old["exclude"], old["extra"])
    d["locations"] = old.get("locations", {})
    issues = []

    def finding(code, kind, title, why, next_action, paths, **args):
        content = dict(
            id=code,
            kind=kind,
            title=title,
            why=why,
            action=next_action,
            paths=paths,
            **args,
        )
        content["fingerprint"] = m.token(content)
        issues.append(content)

    try:
        checks = production.verify(d)
    except (OSError, KeyError, TypeError, ValueError, SyntaxError) as e:
        checks = dict(
            passed=False,
            checks={"Read project configuration": False},
            observations=str(e),
        )
    failed = [n for n, v in checks["checks"].items() if not v and n != "instructions"]
    folders = []
    if (
        failed
        and key not in ("frontier", "puzzle-example")
        and (root / "game.json").is_file()
        and (root / "PATHS.md").is_file()
    ):
        import starter

        try:
            expected = starter.layout(owner.read(root / "game.json"))[0]
            folders = [
                n
                for n in failed
                if n in expected and not survey.safe(root / n).exists()
            ]
            failed = [n for n in failed if n not in folders]
        except (OSError, ValueError, KeyError, TypeError):
            pass
    for n in failed:
        finding(
            "check-" + n,
            "blocked",
            "Check failed · " + n,
            "The setup verifier could not confirm this input. A missing or changed reference can affect the build.",
            "Inspect the owning file before changing anything.",
            [str(root / n)] if "/" in n else [str(root)],
            proof=checks["observations"],
        )
    with closing(owner.connection()) as db, db:
        db.execute("begin immediate")
        if m.get(db, key, "inventory") != old:
            raise ValueError("Inventory changed during scan. Run again.")
        m.save(db, key, "inventory", d)
        try:
            guide = m.revise(key, d, owner.DB)[2]
            if guide["conflicts"]:
                raise ValueError(str(guide["conflicts"]))
            if folders:
                finding(
                    "folders",
                    "blocked" if failed else "fix",
                    "Restore missing project folders",
                    "These directories are declared in game.json and the starter layout, but are absent on disk.",
                    "Recreate only empty folders. This does not recover missing assets."
                    + (" Also review the guide diff." if guide["diff"] else ""),
                    [str(root / n) for n in folders],
                    directories=folders,
                    diff=guide["diff"],
                )
            elif guide["diff"]:
                missing = not (root / "AGENTS.md").exists()
                reason = (
                    "A builder joining this folder cannot read a root project guide."
                    if missing
                    else "Managed instructions differ from the current project map or commands."
                )
                paths = [str(root / "AGENTS.md")]
                if "busy gate" in guide["diff"] and "book → keep" in guide["diff"]:
                    reason = "AGENTS.md tells a builder to wait for animation. The current move calls book() directly. Correct the instructions before investigating lost rewards."
                    paths += [
                        str(root / "src/main.js")
                        + ":"
                        + str(i)
                        + "  "
                        + s.strip()[:120]
                        for i, s in enumerate(
                            (root / "src/main.js")
                            .read_text(encoding="utf-8-sig")
                            .splitlines(),
                            1,
                        )
                        if "book(); return true" in s
                        or "function book()" in s
                        or "game.save('progress'" in s
                    ]
                finding(
                    "guide",
                    "blocked" if failed else "fix",
                    "Create the builder guide"
                    if missing
                    else "Update builder instructions",
                    reason,
                    "Review the managed AGENTS.md changes. Keep the rest of the file intact."
                    if not failed
                    else "Resolve the failed checks first.",
                    paths,
                    diff=guide["diff"],
                )
        except (ValueError, OSError) as e:
            finding(
                "guide-conflict",
                "blocked",
                "Instructions need a manual review",
                str(e),
                "Resolve conflicting project IDs or managed markers first.",
                [str(root / "AGENTS.md")],
            )
        if key == "puzzle-example":
            def matches(rel, tokens):
                p = survey.safe(root / rel)
                if not p.is_file() or not p.resolve().is_relative_to(root.resolve()):
                    return []
                return [[str(p) + ":" + str(n), "Source", line.strip()[:200]]
                        for n, line in enumerate(p.read_text("utf-8-sig", errors="replace").splitlines(), 1)
                        if any(token in line for token in tokens)]
            stale = matches("README.md", ["Block-Buildup", "swapping tiles and dropping pairs"])
            mode = matches("src/blocks.js", ["mode: 'block_smash'"])
            tap = matches("src/blocks.js", ["action.type === 'tap'"])
            if stale and mode and tap:
                finding("block-doc", "check", "The README describes the old block game",
                        "The guide calls it Block-Buildup. The board now uses Block Smash and accepts taps.",
                        "Update the level description and controls in README.md. Leave the board code in place.",
                        [str(root / "README.md"), str(root / "src/blocks.js")],
                        references=stale + mode + tap,
                        verify="Compare the instructions with a tap on a group in a disposable block level. Scan again after editing.")
        for f in d["findings"]:
            name = f["id"]
            kind = (
                "keep"
                if name in ("layout", "settlement-1")
                or name.startswith("route-")
                and not failed
                else "check"
            )
            title = {
                "win": "Verify win persistence on the current build",
                "wheel": "Can players see where the water goes before the message?",
                "layout": "Keep the current layout",
                "settlement-1": "Keep the settlement separate",
            }.get(name, name)
            if name.startswith("route-"):
                title = "Keep the packaged input " + Path(f["path"]).name
            if name == "ownership":
                title = "Which file starts this game?"
            paths = [f["path"]]
            refs = [
                x
                for x in d["trace"]
                if x[0].startswith(f["path"]) or Path(f["path"]).name in str(x[2:])
            ]
            if name == "layout" and d["adapter"] == "Unreal Sample Level":
                title = "Leave the seven Sample Level files together"
                plan = owner.BASE / "records05/frontier-comparison.json"
                if plan.exists():
                    for op in owner.read(plan)["after"]["items"]:
                        if op["kind"] == "move":
                            p = root / op["from"]
                            paths.append(
                                str(p) + (" · present" if p.is_file() else " · missing")
                            )
                        if op["kind"] == "edit":
                            p = root / op["path"]
                            if p.is_file():
                                refs.extend(
                                    [
                                        str(p) + ":" + str(i) + " " + line
                                        for i, line in enumerate(
                                            p.read_text(
                                                encoding="utf-8-sig"
                                            ).splitlines(),
                                            1,
                                        )
                                        if "#include" in line and "SampleLevel" in line
                                    ]
                                )
            finding(
                name,
                kind,
                title,
                f["impact"],
                "Leave in place. No file move is proposed."
                if kind == "keep"
                else f["correction"],
                paths,
                proof=f["evidence"],
                verify=f["verify"],
                references=refs[:18],
            )
        for note in issues:
            code = note["id"]
            if code.startswith("route-") and note["kind"] == "keep" and any("RuntimeDependencies.Add" in str(r) for r in note["references"]):
                note.update(why="The build stages this table as a loose file. Moving it could leave the packaged walkthrough without a route.",
                            action="Keep it beside the Unreal project. Check the build rule and the map selector together before renaming it.")
            if code == "guide" and key == "puzzle-example" and "book()" in note["why"]:
                note.update(references=matches("AGENTS.md", ["busy gate"]) + matches("src/main.js", ["book(); return true", "function book()"]))
            if code == "layout" and d["adapter"] == "Unreal Sample Level":
                note.update(action="Leave the gameplay files together. A move needs matching include changes and a separate test build.")
            if code == "layout" and key == "puzzle-example":
                note.update(action="Edit modules in src. Use tools/build.cjs to rebuild the game. Keep archived scripts separate.")
            note["fingerprint"] = m.token({k:v for k,v in note.items() if k != "fingerprint"})
        before = set(tuple(x[:2]) for x in old["files"])
        after = set(tuple(x[:2]) for x in d["files"])
        changes = {
            k: [
                str(Path([d["root"], *d["extra"]][i]) / n)
                for i, n in sorted(delta)[:30]
            ]
            for k, delta in [("added", after - before), ("removed", before - after)]
        }
        summary = dict(
            when=now(),
            files=len(after),
            added=len(after - before),
            removed=len(before - after),
            passed=sum(bool(v) for v in checks["checks"].values()),
            total=len(checks["checks"]),
            counts={
                kind: sum(x["kind"] == kind for x in issues)
                for kind in ["fix", "check", "blocked", "keep"]
            },
        )
        report = dict(
            project=key,
            root=str(root),
            extra=d["extra"],
            summary=summary,
            issues=issues,
            changes=changes,
            checks=checks,
            skipCount=len(d["skipped"]),
            skipped=d["skipped"][:25],
            map=owner.roles(d),
        )
        report["stamp"] = m.token(report)
        store(db, "report/" + key, report)
        store(db, "summary/" + key, summary)
    return report


def call(owner, key, a):
    op = a["op"]
    if op in ("inspectionResult","inspectionStatus","inspectFiles"):
        return inspection(owner,key,a)
    if op == "discover":
        return folder_search(a["root"])
    with closing(owner.connection()) as db, db:
        profile = local(db, "profile", {})
        if op == "workspace":
            return dict(
                profile=profile,
                games=library(db),
                draft=local(db, "draft"),
                account=getpass.getuser(),
            )
        if op == "activity":
            return dict(
                last=db.execute(
                    "select max(id) from entries where project=?", (key,)
                ).fetchone()[0],
                when=local(db, "summary/" + key, {}).get("when"),
            )
        if op == "draft":
            store(db, "draft", a["value"])
            return True
        if op == "profile":
            games = library(db)
            name = a["name"].strip()
            if len(name) > 80:
                raise ValueError("Enter a display name up to 80 characters.")
            if any(k not in games for k in a["games"]):
                raise ValueError("Refresh the project list.")
            selected = {k: games[k]["root"] for k in a["games"]}
            if a["games"] != selected:
                raise ValueError("A project root changed. Review the paths again.")
            p = dict(
                name=name,
                brand=a.get("brand", "").strip()[:45] or "Game Workbench",
                style=a.get("style", "Guided"),
                preferences=a["preferences"].strip(),
                share=bool(a["share"]),
                games=selected,
                when=now(),
            )
            store(db, "profile", p)
            return p
        if op == "directoryPreview":
            game = library(db).get(key)
            report = local(db, "report/" + key)
            if game and report and game["root"] == report["root"] and report["project"] == key:
                return report
            return None
        if key not in profile.get("games", {}):
            raise ValueError("Confirm this game and its folder in My workspace first.")
        d = m.get(db, key, "inventory")
        if profile["games"][key] != d["root"]:
            raise ValueError("The folder changed. Confirm this game's new root.")
        if op == "scanResult":
            report = local(db, "report/" + key)
            if report:
                for f in report["issues"]:
                    f["decision"] = local(db, key + "/decision/" + f["fingerprint"])
            return report
        if op != "scan":
            report = local(db, "report/" + key)
            if not report or report["stamp"] != a["stamp"]:
                raise ValueError("This report changed. Review the latest scan.")
            f = next(x for x in report["issues"] if x["id"] == a["issue"])
            if op == "disposition":
                if a["decision"] not in ["Later", "Keep as is", "Reopen"]:
                    raise ValueError("Unknown decision")
                value = dict(
                    choice=a["decision"], reason=a.get("reason", ""), when=now()
                )
                store(db, key + "/decision/" + f["fingerprint"], value)
                return value
            if f["kind"] != "fix" or f["id"] not in ("guide", "folders"):
                raise ValueError("Only reviewed guide repairs are automatic here.")
    if op == "scan":
        return live_scan(owner, key)
    spec = dict(
        reason="Refresh the scoped builder instructions from the checked project map."
    )
    if f.get("directories"):
        spec.update(
            reason="Restore missing empty starter directories",
            directories=f["directories"],
        )
    plan = owner.invoke(key, dict(op="repair", spec=spec))
    if (
        plan["diffs"].get("AGENTS.md", "") != f["diff"]
        or plan["manual"]
        or not plan["complete"]
    ):
        raise ValueError("Project changed or repair blocked. Scan again.")
    if op == "fixPreview":
        return plan
    if a.get("review") != plan["review"] or a.get("approve") is not True:
        raise ValueError("Approve the current diff first.")
    fresh = live_scan(owner, key)
    if not any(x["fingerprint"] == f["fingerprint"] for x in fresh["issues"]):
        raise ValueError("The scan changed before approval. Review again.")
    result = owner.invoke(
        key,
        dict(
            op="repair",
            spec=spec,
            apply=a["review"],
            approval="Owner confirmed the displayed setup changes in Game Workbench.",
        ),
    )
    return dict(result=result, report=live_scan(owner, key))

# Deep scans run independently so large packages do not block the owner window.
import threading
_inspections = {}
_scan_lock = threading.Lock()

def save_inspection(owner,key,report):
    with closing(owner.connection()) as db, db:
        db.execute("begin immediate")
        if m.get(db,key,"inventory")["root"] != report["root"]:
            raise ValueError("Project folder changed. Discarding this inspection.")
        store(db,"inspection/"+key,report)

def inspection(owner,key,a):
    import housekeeping
    with closing(owner.connection()) as db:
        game=library(db).get(key)
        if not game:
            raise ValueError("Unknown project")
        root=game["root"]
        token=(str(owner.DB),key,root)
        if a["op"]=="inspectionStatus":
            return _inspections.get(token,{"running":False})
        if a["op"]=="inspectionResult":
            result=local(db,"inspection/"+key)
            if not result or result["root"]!=root:return None
            return result
        if local(db,"profile",{}).get("games",{}).get(key)!=root:
            raise ValueError("Confirm the project in setup before scanning.")
        inventory=m.get(db,key,"inventory")
        active=owner.roles(inventory)["Active game"]
    def run():
        try:
            def update(done,total):
                _inspections[token]=dict(running=True,message=f"Comparing file contents. {done:,} of {total:,} candidates.")
            data=housekeeping.index(root,inventory["exclude"],update)
            _inspections[token]=dict(running=True,message="Checking project copies and references.")
            save_inspection(owner,key,housekeeping.build(data,active))
            _inspections[token]=dict(running=False)
        except Exception as e:
            _inspections[token]=dict(running=False,error=str(e))
    with _scan_lock:
        if not _inspections.get(token,{}).get("running"):
            _inspections[token]=dict(running=True,message="Listing project files.")
            threading.Thread(target=run,daemon=True).start()
    return _inspections[token]

