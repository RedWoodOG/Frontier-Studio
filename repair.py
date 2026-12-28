"""Reviewed maintenance batches. Only plain documentation is movable here."""

import json, sqlite3, uuid, difflib, hashlib
from pathlib import Path
from contextlib import closing
import maintenance as m, production
from survey import safe, scan, SKIP, digest


def sha(b):
    return hashlib.sha256(b).hexdigest() if b is not None else None


def bytes_at(p):
    return p.read_bytes() if p.exists() else None


def manifest(root, d, spec, key, path):
    if (
        not isinstance(spec, dict)
        or set(spec) - {"reason", "directories", "moves", "edits", "locations"}
        or not str(spec.get("reason", "")).strip()
    ):
        raise ValueError("Supply a reason and supported fields")
    for field in ("directories", "edits", "moves"):
        if not isinstance(spec.get(field, []), list):
            raise ValueError(field + " must be a list")
    if not isinstance(spec.get("locations", {}), dict):
        raise ValueError("locations must map paths to labels")
    before = {}
    after = {}
    dirs = set()
    manual = []

    def file(n):
        p = m.local(root, n)
        if {x.lower() for x in Path(n).parts} & SKIP or any(
            (n.lower() + "/").startswith(
                e.strip("/").replace(chr(92), "/").lower() + "/"
            )
            for e in ["migration/originals", *d["exclude"]]
        ):
            raise ValueError("Excluded path")
        return p

    def parents(p):
        while p != root and not p.exists():
            dirs.add(p.relative_to(root).as_posix())
            p = p.parent
        if not p.is_dir():
            raise ValueError("Parent is a file")

    def doc(n):
        p = file(n)
        if (
            p.suffix.lower() not in (".md", ".txt")
            or p.name.lower() in ("agents.md", "claude.md")
            or set(x.lower() for x in p.parts[len(root.parts) :])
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
        ):
            raise ValueError("Only loose documentation can be edited")
        return p

    for n in spec.get("directories", []):
        parents(file(n))
    moves = spec.get("moves", [])
    ops = (
        m.plan(root, moves, {x["id"] for x in d["findings"]}, d)["operations"]
        if moves
        else []
    )
    for o in ops:
        a, b = o["from"], o["to"]
        p, q = file(a), file(b)
        if (
            not p.is_file()
            or q.exists()
            or any(x in [file(n) for n in before] for x in [p, q])
        ):
            raise ValueError("Missing source, collision or duplicate")
        try:
            doc(a)
            doc(b)
        except ValueError:
            task = (
                "Use Content Browser Move Here, inspect Reference Viewer, fix redirectors, resave and reopen affected maps."
                if p.suffix.lower() in (".uasset", ".umap")
                else "Refactor with the project toolchain, update build inputs and rebuild affected targets on a separate copy."
            )
            manual.append(
                dict(
                    source=a,
                    destination=b,
                    operation=task,
                    consumers=o["references"],
                    checks=o["checks"],
                )
            )
            continue
        parents(q.parent)
        before[a] = p.read_bytes()
        before[b] = None
        after[b] = before[a]
        after[a] = None
    for e in spec.get("edits", []):
        n = e["path"]
        p = doc(n)
        if n not in before:
            before[n] = after[n] = p.read_bytes()
        if (
            not after[n]
            or not e["old"]
            or not e["new"]
            or after[n].count(e["old"].encode()) != 1
        ):
            raise ValueError("Expected one distinct old text in " + n)
        after[n] = after[n].replace(e["old"].encode(), e["new"].encode())
    for o in ops:
        if o["from"] not in before:
            continue
        for n in o["references"]:
            if n == "AGENTS.md":
                continue
            if (
                n not in after
                or not after[n]
                or Path(o["from"]).name.lower().encode() in after[n].lower()
                or Path(o["to"]).name.encode() not in after[n]
            ):
                manual.append(
                    dict(
                        path=n,
                        operation="Update reference to "
                        + o["to"]
                        + " and verify the consumer.",
                    )
                )
    if any(file(n) in [file(k) for k in dirs] for n in after):
        raise ValueError("Directory/file conflict")
    locations = dict(d.get("locations", {}))
    for a in ops:
        if a["from"] in locations:
            locations[a["to"]] = locations.pop(a["from"])
    for n, label in spec.get("locations", {}).items():
        if (
            not isinstance(label, str)
            or not label.strip()
            or "\n" in label
            or "\r" in label
        ):
            raise ValueError("Use a single-line label")
        if not (
            n in dirs or after.get(n) is not None or file(n).exists() and n not in after
        ):
            raise ValueError("Unknown location " + n)
        locations[n] = label
    f, new, g = m.revise(key, dict(d, locations=locations), path)
    if g["conflicts"]:
        raise ValueError(str(g["conflicts"]))
    if g["diff"]:
        before["AGENTS.md"] = bytes_at(f)
        after["AGENTS.md"] = new
    for o in ops:
        if Path(o["from"]).name.lower().encode() in new.lower():
            manual.append(
                dict(
                    path="AGENTS.md",
                    operation="Resolve remaining reference to " + o["from"],
                )
            )
    if any(n in dirs for n in before):
        raise ValueError("Ambiguous directory change")
    if len({file(n) for n in before}) != len(before):
        raise ValueError("Ambiguous path")
    diffs = {}
    for n, b in before.items():
        if b == after[n]:
            continue
        diffs[n] = "".join(
            difflib.unified_diff(
                (b or b"").decode().splitlines(True),
                (after[n] or b"").decode().splitlines(True),
                n,
                n + " proposed",
            )
        )
    plan = dict(
        root=str(root),
        project=key,
        spec=spec,
        manual=manual,
        operations=ops,
        directories=sorted(dirs, key=lambda n: (n.count("/"), n)),
        before={n: sha(b) for n, b in before.items()},
        after={n: sha(b) for n, b in after.items()},
        diffs=diffs,
        old_locations=d.get("locations", {}),
        locations=locations,
        scopes=d.get("instruction_hashes", {}),
    )
    return plan, before, after


def restore(root, values):
    for n, b in values.items():
        p = m.local(root, n)
        if b is None:
            p.unlink(missing_ok=True)
        else:
            m.replace(p, b)


def refresh(db, key, d, locations):
    current = scan(safe(d["root"]), d["exclude"], d["extra"])
    current["locations"] = locations
    m.save(db, key, "inventory", current)
    return current


def account(plan):
    # Standalone repairs have a single reviewed source, no subset argument.
    import planning

    ops = []
    decisions = []

    def add(kind, details, reason=None):
        ident = details.get("id", kind + "-" + m.token(details)[:16])
        if not planning.valid_id(ident):
            raise ValueError("Invalid repair ID")
        ops.append(dict(id=ident, kind=kind, details=details))
        decisions.append(
            dict(
                id=ident, status="manual" if reason else "included", reason=reason or ""
            )
        )
        return ident

    for n in plan["directories"]:
        add("mkdir", dict(path=n))
    for n in plan["spec"].get("directories", []):
        if n not in plan["directories"]:
            add("mkdir", dict(path=n), "Already exists. No creation needed.")
            decisions[-1]["status"] = "deferred"
    for n, label in plan["spec"].get("locations", {}).items():
        add("location", dict(path=n, label=label))
        if plan["old_locations"].get(n) == label:
            decisions[-1].update(status="deferred", reason="Location already recorded.")
    for move, original in zip(
        plan["operations"], plan["spec"].get("moves", []), strict=True
    ):
        if set(original) & {
            "parent",
            "requires",
            "group",
            "status",
            "covered_by",
            "dependencies",
        }:
            raise ValueError(
                "Use a reviewed proposal for dependencies, groups or dispositions"
            )
        why = next(
            (x["operation"] for x in plan["manual"] if x.get("source") == move["from"]),
            None,
        )
        move["id"] = add("move", original, why)
    for edit in plan["spec"].get("edits", []):
        add("edit", edit)
    if "AGENTS.md" in plan["diffs"]:
        add("guide", dict(path="AGENTS.md"))
    cat = dict(
        source=dict(standalone=m.token(plan["spec"]), project=plan["project"]),
        operations=ops,
    )
    summary = planning.reconcile(
        cat, decisions, allowed=("move", "mkdir", "edit", "guide", "location")
    )
    summary["executable"] = (
        summary["complete"]
        and not plan["manual"]
        and bool(summary["counts"].get("included"))
    )
    return summary


def run(dbpath, project, file, apply=None, approval=None):
    spec = json.loads(Path(file).read_text(encoding="utf-8-sig"))
    if isinstance(spec, dict) and "catalog" in spec:
        if apply:
            if not (approval or "").strip():
                raise ValueError("Missing approval source")
            with closing(sqlite3.connect(dbpath)) as conn:
                if m.get(conn, project, "plan-" + apply).get("selection") != spec:
                    raise ValueError("Selection changed since review")
            return m.dispatch(
                dbpath, "apply-plan", project, review=apply, approval=approval
            )
        return m.dispatch(dbpath, "plan", project, selection=spec)
    path = Path(dbpath).absolute()
    with closing(sqlite3.connect(path, timeout=60)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        d = m.get(db, project, "inventory")
        root = safe(d["root"])
        plan, old, new = manifest(
            root,
            d,
            spec,
            project,
            path,
        )
        plan.update(account(plan))
        review = m.token(plan)
        if not apply:
            return dict(plan, review=review)
        if (
            not plan["complete"]
            or review != apply
            or plan["manual"]
            or not (approval or "").strip()
        ):
            raise ValueError(
                "Stale review, unresolved manual operation or missing approval source"
            )
        if not plan["diffs"] and not plan["directories"]:
            return dict(
                unchanged=True,
                applied=[],
                **{
                    k: plan[k]
                    for k in ("source", "items", "counts", "total", "complete")
                },
            )
        cid = uuid.uuid4().hex
        backup = safe(path.parent / "changes" / cid)
        backup.mkdir(parents=True)
        for n, b in old.items():
            if b is None:
                continue
            target = m.local(backup, n)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b)
            if digest(target) != sha(b):
                raise ValueError("Backup failed")
        change = dict(
            plan,
            type="repair",
            applied=[x["id"] for x in plan["items"] if x["status"] == "included"],
            change=cid,
            backup=str(backup),
            approval=approval,
            review=review,
        )
        (backup / "manifest.json").write_text(json.dumps(change, indent=2))
        made = []
        touched = {}
        try:
            for n in plan["directories"]:
                p = m.local(root, n)
                p.mkdir()
                made.append(p)
            for n, b in sorted(new.items(), key=lambda t: t[1] is None):
                p = m.local(root, n)
                if bytes_at(p) != old[n]:
                    raise ValueError("File drift " + n)
                if old[n] is None:
                    with p.open("xb") as f:
                        touched[n] = None
                        f.write(b)
                else:
                    touched[n] = old[n]
                    if b is None:
                        p.unlink()
                    else:
                        m.replace(p, b)
            if any(bytes_at(m.local(root, n)) != b for n, b in new.items()):
                raise ValueError("Readback mismatch")
            fresh = refresh(db, project, d, plan["locations"])
            if m.revise(project, fresh, path)[2]["diff"]:
                raise ValueError("Instructions changed during apply")
            result = production.verify(fresh)
            if not result["passed"]:
                raise ValueError("Setup failed " + str(result))
            change["verified"] = result
            m.save(db, project, "change-" + cid, change)
            entry = m.append(
                db,
                project,
                "evidence",
                {k: v for k, v in change.items() if k not in ("diffs", "scopes")},
            )
            db.commit()
        except BaseException:
            restore(root, touched)
            for p in reversed(made):
                p.rmdir()
            raise
        return dict(
            change=cid,
            backup=str(backup),
            entry=entry,
            files=list(plan["diffs"]),
            applied=change["applied"],
            **{k: plan[k] for k in ("source", "items", "counts", "total", "complete")},
            directories=plan["directories"],
            verified=result,
        )


def undo(db, key, d, c):
    root = safe(d["root"])
    backup = safe(c["backup"])
    old = {}
    current = {}
    for n, h in c["before"].items():
        old[n] = m.local(backup, n).read_bytes() if h else None
        current[n] = bytes_at(m.local(root, n))
        if sha(old[n]) != h or sha(current[n]) != c["after"][n]:
            raise ValueError("Rollback drift " + n)
    dirs = [m.local(root, n) for n in c["directories"]]
    owned = set(dirs) | {m.local(root, n) for n in current}
    if any(any(x not in owned for x in p.iterdir()) for p in dirs):
        raise ValueError("New directory contains unrelated work")
    try:
        restore(root, old)
        for p in reversed(dirs):
            p.rmdir()
        if any(bytes_at(m.local(root, n)) != b for n, b in old.items()):
            raise ValueError("Rollback mismatch")
        refresh(db, key, d, c["old_locations"])
        c["rolled_back"] = True
        m.save(db, key, "change-" + c["change"], c)
        entry = m.append(
            db, key, "evidence", dict(rollback=c["change"], restored=list(old))
        )
        db.commit()
    except BaseException:
        for p in dirs:
            p.mkdir(exist_ok=True)
        restore(root, current)
        raise
    return dict(entry=entry, restored=list(old))
