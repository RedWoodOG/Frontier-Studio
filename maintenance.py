"""Operations shared by argparse and the stdio server. Write approvals stay local."""

import difflib, hashlib, json, os, re, shutil, sqlite3, tempfile, uuid
from contextlib import closing
from pathlib import Path
from survey import scan, safe, digest, walk, TEXT
from starter import layout
import project_index

START = "<!-- game-workbench:begin -->"
END = "<!-- game-workbench:end -->"
VIEWS = ["inventory", "findings", "instructions", "status", "evidence", *project_index.VIEWS]


def token(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def table(db):
    db.execute(
        "CREATE TABLE IF NOT EXISTS wb03(project TEXT, name TEXT, body TEXT, PRIMARY KEY(project,name))"
    )


def save(db, key, name, obj):
    if name == "inventory":
        if db.execute("DELETE FROM wb03 WHERE project=? AND name=?", (key,project_index.VERSION)).rowcount:
            db.execute("DELETE FROM game_search WHERE project=?", (key,))
    if name == "inventory" and "guidance" in obj:
        row = db.execute("SELECT data FROM projects WHERE id=?", (key,)).fetchone()
        roles = json.loads(row[0]).get("owner_map", {}) if row else {}
        if roles:
            obj["guidance"] = [
                "Owner map / " + role + " — " + value
                for role, value in roles.items() if value
            ] + [line for line in obj["guidance"] if not line.startswith("Owner map / ")]
    db.execute(
        "INSERT OR REPLACE INTO wb03 VALUES(?,?,?)", (key, name, json.dumps(obj))
    )


def get(db, key, name):
    row = db.execute(
        "SELECT body FROM wb03 WHERE project=? AND name=?", (key, name)
    ).fetchone()
    if not row:
        raise ValueError("Missing " + name + " for " + key)
    return json.loads(row[0])


def append(db, key, kind, body, ref=None):
    return db.execute(
        "INSERT INTO entries(project,kind,body,ref) VALUES(?,?,?,?)",
        (key, kind, json.dumps(body), ref),
    ).lastrowid


def guide(key, data, dbpath):
    root = Path(data["root"])
    lines = [
        START,
        "## Game Workbench 0.4",
        f"Project ID {key}. Root {root}.",
        f"Call project_brief for {key}, then project_read with project {key} and view status, findings, inventory, instructions or evidence. Use offset and limit for file rows.",
        f'Full inventory via python "{Path(__file__).with_name("workbench.py")}" --db "{dbpath}" read {key} inventory --limit 0',
        "Read play_context for current intent, references, approval and prior candidates. Use propose_change, wait for an owner decision, then begin_pass before edits. Return the runnable file and captures with return_candidate. Preserve earlier passes.",
        "Read the root and relevant nested instructions. Search existing work before replacing it. Back up files before maintenance. Never use personal saves for trials.",
        "Check current milestone, acceptance, open proposals and owner decisions before work. Audit cases are historical. Follow newer owner direction.",
        project_index.GUIDE,
        "Check production_help before proposing a custom solution. Consult project_read status and play_context for milestone and decision history.",
        f"Use open_task with project {key} to list work, add intent to start or task to resume. Read the latest feedback and open checks before editing. Keep breakdowns, discoveries and passes on that task.",
        f'From the repository root run python "{Path(__file__).with_name("workbench.py")}" --db "{dbpath}" check-setup {key} for a static check. Engine commands below need separate verification.',
        *data["guidance"],
        *[
            f"- {path} — {label}"
            for path, label in sorted(data.get("locations", {}).items())
        ],
        "### Local commands and placement",
        *["- " + x for x in data["commands"]],
        "Recheck commands and paths after changes. Capture examples are unverified until run. Treat test outputs as disposable.",
        f'Check processes before heavy work. Use heavy-run "{Path(__file__).resolve().parent / "heavy.lock"}" -- with foreground jobs. Leave other instances running.',
        "Review in the player camera at normal distance. Record nonvisual checks separately. A render alone cannot establish comprehension.",
        "For visual review attach an actual screenshot or clip, build, scene, camera, settings and expected change. State headless limitations and request a presented check.",
        "Close with record_evidence then session_handoff referencing the finding and evidence ID. Keep decisions with the owner.",
        END,
    ]
    return "\n".join(lines)


def revise(key, d, dbpath):
    f = safe(Path(d["root"]) / "AGENTS.md")
    raw = f.read_bytes() if f.exists() else b""
    old = raw.decode("utf8")
    newline = "\r\n" if "\r\n" in old else "\n"
    section = guide(key, d, dbpath).replace("\n", newline)
    if START in old or END in old:
        if (
            old.count(START) != 1
            or old.count(END) != 1
            or old.index(START) > old.index(END)
        ):
            raise ValueError("Malformed managed markers")
        new = old[: old.index(START)] + section + old[old.index(END) + len(END) :]
    else:
        new = old + (newline * 2 if old else "") + section + newline
    # Only retire an exact v0.2 boilerplate match. Leave custom text and the scoped trial rule alone.
    import operations

    legacy = operations.GUIDE.split("Start by", 1)[1].strip()
    original = "Start by " + legacy
    if START in old:
        before, after = new.split(START, 1)
        if "Game Workbench session instructions" in before:
            for eol in ("\r\n", "\n"):
                before = before.replace(original.replace("\n", eol) + eol + eol, "")
        new = before + START + after
    conflicts = list(d["conflicts"])
    for n, h in d.get("instruction_hashes", {}).items():
        if n != "AGENTS.md" and digest(safe(Path(d["root"]) / n)) != h:
            conflicts.append([n, "Nested rules changed", "Reinspect before merge"])
    for found in re.findall(r"Project ID [" + chr(96) + r"]?([\w.-]+)", old):
        if found.rstrip(".") != key:
            conflicts.append(
                [str(f), found, "Resolve conflicting project ID before merge"]
            )
    diff = "".join(
        difflib.unified_diff(
            old.splitlines(True),
            new.splitlines(True),
            "AGENTS.md",
            "AGENTS.md proposed",
        )
    )
    return (
        f,
        new.encode(),
        dict(
            diff=diff,
            review=token([str(f), old, new, f.exists(), conflicts]),
            conflicts=conflicts,
        ),
    )


def replace(path, content):
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(content)
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def local(root, n):
    if isinstance(n, str) and any(
        os.path.isreserved(x) for x in n.split("/") if hasattr(os.path, "isreserved")
    ):
        raise ValueError("Reserved filename")
    if (
        not isinstance(n, str)
        or not n
        or any(v in n for v in ["\\", ":"])
        or Path(n).anchor
        or any(
            x.startswith(".") or x.endswith((" ", ".")) or not x for x in n.split("/")
        )
    ):
        raise ValueError("Unsafe relative path " + str(n))
    return safe(root / n)


def references(root, paths, exclude):
    skipped = []
    refs = {n: [] for n in paths}
    for name in walk(root, exclude, skipped):
        p = root / name
        if p.suffix.lower() not in TEXT:
            continue
        if p.stat().st_size > 4000000:
            skipped.append([name, "large text"])
            continue
        text = p.read_text(encoding="utf8", errors="ignore").lower()
        for n in paths:
            if name != n and Path(n).name.lower() in text:
                refs[n].append(name)
    return refs, skipped


def plan(root, moves, ids, d):
    if not isinstance(moves, list) or not moves:
        raise ValueError("Supply a nonempty JSON list")
    ops = []
    known = {n for i, n, _ in d["files"] if i == 0}
    for m in moves:
        for k in ("from", "to", "finding", "why", "checks"):
            if not m.get(k):
                raise ValueError("Missing " + k)
        if m["finding"] not in ids:
            raise ValueError("Unknown finding")
        p = local(root, m["from"])
        local(root, m["to"])
        from survey import SKIP

        for n in (m["from"], m["to"]):
            if set(n.lower().split("/")) & SKIP or any(
                ("/" + n.lower() + "/").startswith(
                    "/" + x.replace(chr(92), "/").lower().strip("/") + "/"
                )
                for x in ["migration/originals", *d["exclude"]]
            ):
                raise ValueError("Move crosses scan boundary")
        if m["from"] not in known and p.exists():
            raise ValueError("Source outside inventory")
        ops.append(
            dict(
                m, sha=digest(p) if p.is_file() else None, inverse=[m["to"], m["from"]]
            )
        )
    refs, skips = references(root, [o["from"] for o in ops], d["exclude"])
    for o in ops:
        o["references"] = refs[o["from"]]
        a, b = Path(o["from"]), Path(o["to"])
        allowed = (
            a.suffix.lower() in (".txt", ".md")
            and b.suffix == a.suffix
            and a.name.lower() not in ("agents.md", "claude.md")
            and not set(x.lower() for x in a.parts + b.parts)
            & {
                "content",
                "assets",
                "src",
                "source",
                "runtime",
                "plugins",
                "config",
                "resources",
            }
        )
        o["mode"] = (
            "manual / engine-assisted"
            if not allowed or o["references"]
            else "loose document"
        )
    return dict(
        operations=ops,
        root=str(root),
        limits="Literal filename references in text up to 4MB. Check dynamic links and external consumers manually. Use editor refactor and redirector checks for managed assets.",
        skipped=skips,
    )


def dry(root, ops):
    errors = []
    seen = set()
    for m in ops:
        p, q = local(root, m["from"]), local(root, m["to"])
        if not p.is_file():
            errors.append("missing " + str(p))
        elif digest(p) != m["sha"]:
            errors.append("changed " + str(p))
        if q.exists() or q in seen:
            errors.append("collision " + str(q))
        if not q.parent.is_dir():
            errors.append("missing parent " + str(q.parent))
        if p in seen:
            errors.append("reused source " + str(p))
        if m["mode"] != "loose document":
            errors.append("manual " + str(p))
        seen.update([p, q])
    return errors


def transfer(a, b, sha):
    if digest(a) != sha:
        raise ValueError("Source drift")
    with a.open("rb") as src, b.open("xb") as dest:
        try:
            shutil.copyfileobj(src, dest)
        except BaseException:
            dest.close()
            b.unlink()
            raise
    try:
        shutil.copystat(a, b)
        if digest(b) != sha or digest(a) != sha:
            raise ValueError("File changed during transfer")
        a.unlink()
    except BaseException:
        b.unlink()
        raise


def execute(pairs):
    done = []
    try:
        for a, b, sha in pairs:
            transfer(a, b, sha)
            done.append((b, a, sha))
    except BaseException:
        for item in reversed(done):
            transfer(*item)
        raise


def artifact(a):
    path = Path(a["path"]).absolute()
    if a["mode"] not in ("presented", "headless") or a["kind"] not in (
        "screenshot",
        "video",
        "log",
        "profiler",
    ):
        raise ValueError("Invalid mode or artifact kind")
    if not all(str(a[k]).strip() for k in ("path", "build", "scene", "look")):
        raise ValueError("Missing evidence fields")
    visual = a["kind"] in ("screenshot", "video") or a.get("visual")
    ok = path.is_file() and path.stat().st_size > 0
    if ok and visual:
        with path.open("rb") as f:
            b = f.read(32)
        ok = (
            a["kind"] == "screenshot"
            and b.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF8"))
        ) or (
            a["kind"] == "video"
            and (b[4:8] == b"ftyp" or b.startswith(b"\x1aE\xdf\xa3"))
        )
    return dict(
        a,
        visual=bool(visual),
        path=str(path),
        sha256=digest(path) if ok else None,
        status=(
            "unverified: missing or incompatible artifact"
            if not ok
            else "artifact present; review pending"
        ),
        presentation=(
            "Headless. Check the displayed game and input on a presented run."
            if a["mode"] == "headless"
            else "Presented as reported."
        ),
    )


def project_target(root):
    """Bind the review to the parent and any existing empty directory."""
    root = safe(root)
    if not root.name or not root.parent.is_dir():
        raise ValueError("Choose a project folder under an existing parent folder")
    if os.name == "nt" and (root.is_reserved() if not hasattr(os.path, "isreserved") else os.path.isreserved(root.name)):
        raise ValueError("Choose a valid Windows folder name")
    def identity(p):
        st = p.stat()
        return [st.st_dev, st.st_ino, getattr(st, "st_birthtime_ns", None)]
    parent = identity(root.parent)
    if not root.exists():
        return [parent, None]
    if not root.is_dir() or any(root.iterdir()):
        raise ValueError("Choose a new or empty folder. Existing work cannot be overwritten.")
    return [parent, identity(root)]


def dispatch(dbpath, action, project, **a):
    key = project
    if not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.-]*", key):
        raise ValueError("Invalid project ID")
    dbpath = Path(dbpath).absolute()
    if action == "inspect-existing":
        for directory in [a["root"], *(a.get("extra") or [])]:
            if dbpath.resolve().is_relative_to(safe(directory)):
                raise ValueError("Database must be outside scan boundaries")
    if action == "new-project":
        root = safe(a["root"])
        cfg = json.loads(Path(a["config"]).read_text(encoding="utf-8-sig"))
        dirs, files, init = layout(cfg)
        target = project_target(root)
        if dbpath.is_relative_to(root):
            raise ValueError("Place database outside project")
        meta = dict(
            root=str(root),
            guidance=[
                "See PATHS.md and PRODUCTION.md for authoring, tests and packaging."
            ],
            commands=[init],
        )
        files["AGENTS.md"] = guide(key, meta, dbpath) + "\n"
        review = token([key, str(root), target, cfg, dirs, files])
        result = dict(
            root=str(root),
            create_root=target[1] is None,
            directories=dirs,
            files=list(files),
            initializer=init,
            review=review,
        )
        if not a.get("apply"):
            return result
        if a["apply"] != review:
            raise ValueError("Review the current tree first")
    with closing(sqlite3.connect(dbpath)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        if action == "read" and a["view"] in project_index.VIEWS:
            # Cached lookups need no writer lock or project tree access.
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='wb03'").fetchone():
                db.execute("BEGIN")
                if db.execute("SELECT 1 FROM wb03 WHERE project=? AND name=?", (key,project_index.VERSION)).fetchone():
                    return project_index.read(db,key,a["view"],a.get("query") or "",a.get("offset",0),
                                              a.get("limit",100),lambda: get(db,key,"inventory"))
                db.rollback()
        db.execute("BEGIN IMMEDIATE")
        table(db)
        db.execute(
            "CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,data TEXT NOT NULL)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS entries(id INTEGER PRIMARY KEY,project TEXT NOT NULL REFERENCES projects(id),kind TEXT NOT NULL,body TEXT NOT NULL,ref INTEGER REFERENCES entries(id),created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        row = db.execute("SELECT data FROM projects WHERE id=?", (key,)).fetchone()
        if action == "new-project":
            if row:
                raise ValueError("Project ID exists")
            case = dict(
                cfg,
                title=cfg["name"],
                scope=cfg["boundary"],
                assignment=cfg["milestone"],
                sources=[str(root / "PRODUCTION.md")],
            )
            db.execute("INSERT INTO projects VALUES(?,?)", (key, json.dumps(case)))
            created = []
            try:
                if project_target(root) != target:
                    raise ValueError("Project location changed. Preview again.")
                if result["create_root"]:
                    root.mkdir()
                    created.append(root)
                for n in dirs:
                    for p in reversed(
                        [root / n, *list((root / n).parents)[: len(Path(n).parts) - 1]]
                    ):
                        if p not in created:
                            safe(p).mkdir()
                            created.append(p)
                for n, text in files.items():
                    with safe(root / n).open("x", encoding="utf8") as f:
                        created.append(root / n)
                        f.write(text)
                d = scan(root)
                result["verified"] = {name: digest(safe(root / name)) for name in files}
                if not all(safe(root / n).is_dir() for n in dirs) or any(
                    safe(root / n).read_text(encoding="utf8") != text
                    for n, text in files.items()
                ):
                    raise ValueError("Scaffold readback mismatch")
                save(db, key, "inventory", d)
                result["entry"] = append(db, key, "evidence", result)
                db.commit()
            except BaseException:
                for p in reversed(created):
                    try:
                        safe(p)
                        p.rmdir() if p.is_dir() else p.unlink()
                    except (OSError, ValueError):
                        # Never remove an unexpected occupant or follow a replacement link.
                        continue
                raise
            return result
        if action == "inspect-existing":
            root = safe(a["root"])
            if dbpath.is_relative_to(root):
                raise ValueError("Keep database outside the inspected game")
            if (
                row
                and db.execute(
                    "SELECT 1 FROM wb03 WHERE project=? AND name='inventory'", (key,)
                ).fetchone()
                and Path(get(db, key, "inventory")["root"]) != root
            ):
                raise ValueError("ID bound to another root")
            prev = db.execute(
                "SELECT body FROM wb03 WHERE project=? AND name='inventory'", (key,)
            ).fetchone()
            prior = json.loads(prev[0]) if prev else {}
            if a.get("extra") is None:
                a["extra"] = prior.get("extra", [])
            if a.get("exclude") is None:
                a["exclude"] = prior.get("exclude", [])
            d = scan(
                root,
                a.get("exclude") or [],
                [str(safe(p)) for p in a.get("extra") or []],
            )
            d["locations"] = prior.get("locations", {})
            if not row:
                case = dict(
                    title=root.name,
                    milestone="Open",
                    scope=str(root),
                    assignment="Review inspection",
                    acceptance=["Confirm scope"],
                    sources=[str(root)],
                )
                db.execute("INSERT INTO projects VALUES(?,?)", (key, json.dumps(case)))
            save(db, key, "inventory", d)
            return dict(
                project_guide=project_index.GUIDE,
                files=len(d["files"]),
                skipped=len(d["skipped"]),
                **{
                    k: d[k]
                    for k in [
                        "adapter",
                        "roots",
                        "findings",
                        "trace",
                        "instructions",
                        "conflicts",
                    ]
                },
            )
        if not row:
            raise ValueError("Unknown project")
        if action == "read" and a["view"] in project_index.VIEWS:
            return project_index.read(db,key,a["view"],a.get("query") or "",a.get("offset",0),
                                      a.get("limit",100),lambda: get(db,key,"inventory"))
        d = get(db, key, "inventory")
        root = safe(d["root"])
        ids = {x["id"] for x in d["findings"]}
        if action == "read":
            view = a["view"]
            off = a.get("offset", 0)
            lim = a.get("limit", 100)
            if min(off, lim) < 0:
                raise ValueError("Invalid range")
            if view == "inventory":
                files = d["files"]
                if a.get("query"):
                    files = [
                        x for x in files if a["query"].casefold() in str(x).casefold()
                    ]
                if lim:
                    d = dict(
                        d,
                        trace=d["trace"][:30],
                        roots=d["roots"][:20],
                        skipped=d["skipped"][: off + min(lim, 20)],
                    )
                return dict(
                    d,
                    total=len(files),
                    files=files[off : off + lim if lim else None],
                    skipped=d["skipped"][off : off + lim if lim else None],
                )
            if view == "findings":
                return d["findings"]
            if view == "instructions":
                return {
                    n: safe(root / n).read_text(encoding="utf8")
                    for n in d["instructions"]
                    if (root / n).is_file()
                }
            db.row_factory = sqlite3.Row
            entries = [
                dict(x)
                for x in db.execute(
                    "SELECT * FROM entries WHERE project=? ORDER BY id", (key,)
                )
            ]
            if view == "evidence":
                return [x for x in entries if x["kind"] == "evidence"]
            invalid = {
                json.loads(x["body"])["supersedes"]
                for x in entries
                if x["kind"] == "evidence"
                and x["body"].startswith('{"event": "correction", "supersedes":')
            }
            entries = [x for x in entries if x["id"] not in invalid]
            decided = {x["ref"] for x in entries if x["kind"] == "decision"}
            return dict(
                project=key,
                case=json.loads(row[0]),
                project_guide=project_index.GUIDE,
                pending=[
                    x
                    for x in entries
                    if x["kind"] == "proposal" and x["id"] not in decided
                ],
                decisions=[x for x in entries if x["kind"] == "decision"],
                handoffs=[x for x in entries if x["kind"] == "handoff"][-3:],
                root=str(root),
            )
        if action == "evidence":
            if a.get("finding") and a["finding"] not in ids:
                raise ValueError("Unknown finding")
            item = artifact(a)
            return dict(item, id=append(db, key, "evidence", item))
        if action == "handoff":
            if a["finding"] not in ids or not a["next"].strip():
                raise ValueError("A finding and next action are required")
            if not db.execute(
                "SELECT 1 FROM entries WHERE project=? AND id=? AND kind='evidence'",
                (key, a["evidence"]),
            ).fetchone():
                raise ValueError("Expected evidence in this project")
            return dict(id=append(db, key, "handoff", a, a["evidence"]))
        if action in ("proposal-ops", "plan", "dry-run", "apply-plan"):
            import planning

            return planning.handle(db, key, d, dbpath, action, a)
        if action == "guide":
            f, new, result = revise(key, d, dbpath)
            if not a.get("apply") or not result["diff"]:
                return result
            if a["apply"] != result["review"] or result["conflicts"]:
                raise ValueError("Stale review or conflicts")
        if action == "rollback":
            change = get(db, key, "change-" + a["change"])
            if change["root"] != str(root) or change.get("rolled_back"):
                raise ValueError("Invalid rollback")
            if change["type"] == "reconciled":
                import planning

                return planning.undo(db, key, d, change)
            if change["type"] == "repair":
                import repair

                return repair.undo(db, key, d, change)
            if change["type"] == "guide":
                f = safe(root / "AGENTS.md")
                if digest(f) != change["after"]:
                    raise ValueError("Instructions changed since apply")
                if change["before"]:
                    b = Path(change["backup"]) / "AGENTS.md"
                    if digest(b) != change["before"]:
                        raise ValueError("Backup changed")
                    replace(f, b.read_bytes())
                else:
                    f.unlink()
            else:
                pairs = [
                    (local(root, m["to"]), local(root, m["from"]), m["sha"])
                    for m in reversed(change["operations"])
                ]
                if any(b.exists() or digest(p) != h for p, b, h in pairs):
                    raise ValueError("Rollback drift")
                execute(pairs)
            save(
                db,
                key,
                "inventory",
                dict(
                    scan(root, d["exclude"], d["extra"]),
                    locations=d.get("locations", {}),
                ),
            )
            change["rolled_back"] = True
            save(db, key, "change-" + a["change"], change)
            return dict(entry=append(db, key, "evidence", dict(rollback=a["change"])))
        cid = uuid.uuid4().hex
        backup = safe(dbpath.parent / "changes" / cid)
        backup.mkdir(parents=True)
        change = dict(type=action, root=str(root), backup=str(backup), change=cid)
        if action == "guide":
            if f.exists():
                shutil.copy2(f, backup / f.name)
            change.update(
                before=digest(f) if f.exists() else None,
                after=hashlib.sha256(new).hexdigest(),
            )
            if revise(key, d, dbpath)[2] != result:
                raise ValueError("Stale instructions")
            replace(f, new)
            if "AGENTS.md" not in d["instructions"]:
                d["instructions"].append("AGENTS.md")
            save(db, key, "inventory", d)
        else:
            raise ValueError("Unknown maintenance operation")
        save(
            db,
            key,
            "inventory",
            dict(
                scan(root, d["exclude"], d["extra"]), locations=d.get("locations", {})
            ),
        )
        save(db, key, "change-" + cid, change)
        return dict(change, entry=append(db, key, "evidence", change))
