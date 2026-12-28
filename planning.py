"""Reconcile a selection with an independent, reviewed ledger inventory."""

from collections import Counter, defaultdict
from pathlib import Path
import hashlib, json, re, shutil, uuid
import maintenance as m
from survey import safe, digest, SKIP

STATES = ("included", "deferred", "manual", "blocked", "rejected", "covered")


def source(db, key, entry):
    row = db.execute(
        "SELECT body FROM entries WHERE project=? AND id=? AND kind='proposal'",
        (key, entry),
    ).fetchone()
    if not row:
        raise ValueError(f"No proposal {entry} for {key}")
    return row[0]


def jsonfile(p):
    return Path(p).read_text(encoding="utf-8-sig")


def valid_id(x):
    return isinstance(x, str) and bool(re.fullmatch("[A-Za-z0-9_.:-]+", x))


def extract(db, key, entry, mapping=None, confirm=None):
    body = source(db, key, entry)
    stamp = hashlib.sha256(body.encode()).hexdigest()
    ref = dict(project=key, entry=entry, sha256=stamp)
    try:
        raw = json.loads(body)
    except ValueError:
        raw = None
    lines = {str(i): s for i, s in enumerate(body.splitlines(), 1) if s.strip()}
    prose = not (isinstance(raw, dict) and isinstance(raw.get("operations"), list))
    context = {}
    if prose:
        # Retained prose proposals have human transcriptions pinned to exact bytes.
        example = Path(__file__).with_name("proposal_maps") / (stamp + ".json")
        if example.is_file():
            if mapping:
                raise ValueError("Cannot replace a pinned source inventory")
            mapping = example
        if mapping:
            spec = json.loads(jsonfile(mapping))
            if spec.get("sha256") != stamp:
                raise ValueError("Mapping does not match ledger text")
            rows = spec["operations"]
            context = spec.get("context", {})
            if any(not isinstance(v, str) or not v.strip() for v in context.values()):
                raise ValueError("Explain non-operation lines")
            mapped = {str(x["line"]) for x in rows}
            if mapped & context.keys() or (mapped | context.keys()) != lines.keys():
                raise ValueError(
                    "Review source lines "
                    + str(
                        sorted(
                            ((mapped | context.keys()) ^ lines.keys())
                            | (mapped & context.keys())
                        )
                    )
                )
        else:
            # Never turn guessed paths into executable changes. Keep the full
            # source line even when multiple arrow-style examples are recognized.
            rows = []
            for i, text in lines.items():
                rows.append(
                    dict(
                        id="line-" + i, line=int(i), kind="unresolved", description=text
                    )
                )
                for n, pair in enumerate(
                    re.finditer(
                        r"(?P<src>[\w./-]+)\s*(?:->|→)\s*(?P<dst>[\w./-]+)", text
                    ),
                    1,
                ):
                    rows.append(
                        dict(
                            id=f"line-{i}-pair-{n}",
                            line=int(i),
                            kind="candidate",
                            description=pair.group(),
                            **{"from": pair["src"], "to": pair["dst"]},
                        )
                    )
    else:
        if mapping:
            raise ValueError("Use structured proposal operations unchanged")
        if set(raw) - {"operations", "title", "description"}:
            raise ValueError(
                "Unrecognized proposal fields. Put every operation in operations."
            )
        rows = raw["operations"]
    if not isinstance(rows, list) or not rows:
        raise ValueError("No proposal operations")
    ops = []
    for index, x in enumerate(rows, 1):
        if not isinstance(x, dict):
            raise ValueError(f"Invalid operation {index}")
        ident = x.get("id", f"p{entry}-{index}")
        if not valid_id(ident):
            raise ValueError("Invalid operation ID " + str(ident))
        for field in ("kind", "from", "to", "path", "group", "parent"):
            if field in x and (not isinstance(x[field], str) or not x[field].strip()):
                raise ValueError(ident + ": invalid " + field)
        if set(x) & {"status", "reason", "covered_by"}:
            raise ValueError(ident + ": dispositions belong in decisions")
        ops.append(dict(x, id=ident, kind=x.get("kind", "unresolved")))
    cat = dict(source=ref, operations=ops, context=context)
    review = m.token(cat)
    issues = structure(ops)
    if confirm:
        if review != confirm or issues:
            raise ValueError("Cannot confirm: " + ("; ".join(issues) or "stale review"))
        m.save(db, key, "catalog-" + review, cat)
    choices = [
        dict(id=x["id"], status="blocked", reason="Awaiting classification")
        for x in ops
    ]
    return dict(
        cat,
        original=body,
        counts={"blocked": len(ops)},
        items=[
            dict(x, status="blocked", reason="Awaiting classification") for x in ops
        ],
        executable=False,
        review=review,
        confirmed=bool(confirm),
        total=len(ops),
        issues=issues,
        complete=False,
        selection=dict(catalog=review, decisions=choices),
    )


def structure(ops):
    errors = []
    ids = Counter(x["id"] for x in ops)
    graph = {}
    for ident, count in ids.items():
        if count > 1:
            errors.append("duplicate proposal ID " + ident)
    for op in ops:
        ident = op["id"]
        deps = op.get("requires", [])
        if not isinstance(deps, list) or any(not valid_id(v) for v in deps):
            errors.append(ident + ": invalid prerequisites")
            continue
        if set(op) & {"atomic", "atomic_group", "depends_on", "prerequisites"}:
            errors.append(
                ident + ": use group and requires for atomic groups and prerequisites"
            )
        if "dependencies" in op:
            errors.append(ident + ": resolve dependencies into requires IDs")
        if "group" in op and not valid_id(op["group"]):
            errors.append(ident + ": invalid group")
        if "parent" in op and not valid_id(op["parent"]):
            errors.append(ident + ": invalid parent")
            continue
        graph[ident] = deps + ([op["parent"]] if op.get("parent") else [])
        for dep in graph[ident]:
            if dep not in ids:
                errors.append(ident + ": unknown prerequisite " + dep)
    visited = set()

    def visit(n, stack):
        if n in stack:
            errors.append("cycle " + " -> ".join(stack + [n]))
            return
        if n in visited:
            return
        visited.add(n)
        for dep in graph.get(n, []):
            visit(dep, stack + [n])

    for n in graph:
        visit(n, [])
    return errors


def reconcile(cat, choices, allowed=("move", "mkdir")):
    ops = cat["operations"]
    errors = structure(ops)
    expected = {x["id"]: x for x in ops}
    assigned = {}
    groups = defaultdict(list)
    if not isinstance(choices, list):
        raise ValueError("Expected decisions list")
    for choice in choices:
        if not isinstance(choice, dict) or not valid_id(choice.get("id")):
            errors.append("decision missing valid ID")
            continue
        ident = choice["id"]
        if ident in assigned:
            errors.append("duplicate decision " + ident)
        if ident not in expected:
            errors.append("unknown decision " + ident)
        if set(choice) - {"id", "status", "reason", "covered_by"}:
            errors.append(ident + ": decisions cannot change scope or paths")
        assigned[ident] = choice
    rows = []
    for op in ops:
        i = op["id"]
        c = assigned.get(i, {})
        status = c.get("status", "missing")
        reason = c.get("reason", "")
        if not isinstance(status, str):
            status = "invalid"
        if status not in STATES:
            errors.append(i + ": missing or invalid disposition")
        if status != "included" and (not isinstance(reason, str) or not reason.strip()):
            errors.append(i + ": reason required")
        if status == "included" and op["kind"] not in allowed:
            errors.append(i + ": manual or unsupported operation")
        parent = op.get("parent")
        if op.get("from") and op.get("to"):
            for other in ops:
                if (
                    other["id"] == i
                    or other["kind"] not in ("directory", "move")
                    or not other.get("from")
                ):
                    continue
                if Path(other["from"]) in Path(op["from"]).parents:
                    if parent and parent != other["id"]:
                        errors.append(i + ": conflicting parent")
                    parent = other["id"]
        if (
            op.get("requires")
            and op["kind"] == "mkdir"
            and any(x["kind"] != "mkdir" for x in ops if x["id"] in op["requires"])
        ):
            errors.append(i + ": mkdir cannot depend on a later move")
        if parent and status not in ("covered", "rejected"):
            errors.append(i + ": pilot must be covered by " + parent + " or rejected")
        if status == "covered":
            p = c.get("covered_by")
            if (
                not valid_id(p)
                or not parent
                or p != parent
                or p not in expected
                or p == i
            ):
                errors.append(i + ": invalid covering parent " + str(p))
            elif assigned.get(p, {}).get("status") in ("rejected", "covered"):
                errors.append(i + ": inactive covering parent " + p)
            elif op.get("from") and expected[p].get("from"):
                par = expected[p]
                try:
                    if Path(par["to"]) / Path(op["from"]).relative_to(
                        par["from"]
                    ) != Path(op["to"]):
                        errors.append(i + ": destination outside parent move")
                except (ValueError, KeyError):
                    errors.append(i + ": invalid parent paths")
        elif "covered_by" in c:
            errors.append(i + ": unexpected covering parent")
        if status == "included":
            for dep in op.get("requires", []):
                if assigned.get(dep, {}).get("status") != "included":
                    errors.append(i + ": unmet prerequisite " + dep)
        if op.get("group"):
            groups[op["group"]].append(i)
        rows.append(
            dict(op, status=status, reason=reason, covered_by=c.get("covered_by"))
        )
    for group, members in groups.items():
        included = [
            i for i in members if assigned.get(i, {}).get("status") == "included"
        ]
        if included and len(included) != len(members):
            errors.append("partial atomic group " + group + ": " + ", ".join(members))
    counts = Counter(x["status"] for x in rows if isinstance(x["status"], str))
    return dict(
        source=cat["source"],
        total=len(rows),
        counts=dict(counts),
        items=rows,
        complete=not errors,
        issues=errors,
    )


def legacy(data):
    rows = [
        dict(
            o,
            id="legacy-" + str(i),
            status="blocked",
            reason="Missing reviewed proposal inventory",
        )
        for i, o in enumerate(data["operations"], 1)
    ]
    return dict(
        data,
        total=len(rows),
        items=rows,
        counts={"blocked": len(rows)},
        complete=False,
        executable=False,
        issues=[
            "Legacy plan requires reconciliation with the full proposal before apply."
        ],
    )


def inspect_selection(db, key, d, selection):
    if not isinstance(selection, dict) or set(selection) != {"catalog", "decisions"}:
        raise ValueError("Expected catalog and decisions")
    catid = selection["catalog"]
    cat = m.get(db, key, "catalog-" + catid)
    ref = cat["source"]
    if (
        m.token(cat) != catid
        or ref["project"] != key
        or hashlib.sha256(source(db, key, ref["entry"]).encode()).hexdigest()
        != ref["sha256"]
    ):
        raise ValueError("Changed proposal or catalog")
    result = reconcile(cat, selection["decisions"])
    root = safe(d["root"])
    dirs = {}
    moves = []
    issues = result["issues"]
    for row in result["items"]:
        if row["status"] != "included":
            continue
        i = row["id"]
        try:
            if row["kind"] == "mkdir":
                n = row["path"]
                p = m.local(root, n)
                if (
                    p.exists()
                    or p in dirs
                    or {part.lower() for part in Path(n).parts} & SKIP
                    or any(
                        (n.lower() + "/").startswith(
                            x.lower().replace(chr(92), "/").strip("/") + "/"
                        )
                        for x in ["migration/originals", *d["exclude"]]
                    )
                ):
                    raise ValueError("Invalid or occupied directory " + n)
                dirs[p] = i
            elif row["kind"] == "move":
                moves.append(
                    {
                        k: row[k]
                        for k in ("id", "from", "to", "finding", "why", "checks")
                    }
                )
        except (KeyError, ValueError, TypeError) as e:
            issues.append(i + ": " + str(e))
    data = dict(operations=[], root=str(root))
    if moves and result["complete"]:
        try:
            data = m.plan(root, moves, {x["id"] for x in d["findings"]}, d)
        except (KeyError, ValueError, OSError, TypeError) as e:
            issues.append(",".join(x["id"] for x in moves) + ": " + str(e))
        if any(
            x[1]
            not in (
                "cache or private metadata",
                "excluded boundary",
                "large text",
                "link or reparse point",
            )
            for x in data.get("skipped", [])
        ):
            issues.append("Unreadable references")
    for op in data["operations"]:
        if m.local(root, op["to"]) in dirs:
            issues.append(op["id"] + ": directory collision")
    for e in m.dry(root, data["operations"]):
        if (
            e.startswith("missing parent ")
            and Path(e[len("missing parent ") :]) in dirs
        ):
            continue
        who = [
            op["id"]
            for op in moves
            if str(root / op["from"]) in e
            or str(root / op["to"]) in e
            or str((root / op["to"]).parent) == e.removeprefix("missing parent ")
        ]
        issues.append(",".join(who) + ": " + e)
    for p, i in dirs.items():
        if not p.parent.is_dir() and p.parent not in dirs:
            issues.append(i + ": missing parent " + str(p.parent))
    data["directories"] = [
        dict(id=dirs[p], path=p.relative_to(root).as_posix())
        for p in sorted(dirs, key=lambda p: len(p.parts))
    ]
    order = [x["id"] for x in data["directories"] + data["operations"]]
    for x in result["items"]:
        if x["id"] in order:
            for dep in x.get("requires", []):
                if dep in order and order.index(dep) >= order.index(x["id"]):
                    issues.append(
                        x["id"] + ": prerequisite must precede execution " + dep
                    )
    data["selection"] = selection
    data["review_issues"] = list(issues)
    data["source"] = cat["source"]
    data["items"] = result["items"]
    result["complete"] = not issues
    result["executable"] = not issues and bool(data["operations"] or dirs)
    return data, result


def handle(db, key, d, path, action, a):
    if action == "proposal-ops":
        return extract(db, key, **a)
    if action == "plan":
        selection = (
            a["selection"] if "selection" in a else json.loads(jsonfile(a["file"]))
        )
        if isinstance(selection, list):
            return legacy(dict(operations=selection))
        data, result = inspect_selection(db, key, d, selection)
        review = m.token(data)
        m.save(db, key, "plan-" + review, data)
        return dict(data, review=review, **result)
    review = a["review"]
    stored = m.get(db, key, "plan-" + review)
    if "selection" not in stored:
        if action == "apply-plan":
            raise ValueError(legacy(stored)["issues"][0])
        return dict(legacy(stored), review=review)
    data, result = inspect_selection(db, key, d, stored["selection"])
    errors = result["issues"]
    if m.token(stored) != review:
        errors.append("Plan digest mismatch")
        for field in ("items", "directories", "operations"):
            ids = Counter(x.get("id") for x in stored.get(field, []))
            for i, count in ids.items():
                if count > 1:
                    errors.append("duplicate stored ID " + str(i))
            if field == "items":
                for x in result["items"]:
                    if x["id"] not in ids:
                        errors.append("missing stored ID " + x["id"])
    for field in ["operations", "directories"]:
        a1 = {x.get("id"): x for x in data[field]}
        b1 = {x.get("id"): x for x in stored[field]}
        for i in a1.keys() | b1.keys():
            if (
                i in a1
                and i in b1
                and a1[i].get("sha")
                and a1[i].get("sha") != b1[i].get("sha")
            ):
                errors.append(str(i) + ": source hash changed")
            elif a1.get(i) != b1.get(i) and not any(
                str(i) + ":" in err for err in errors
            ):
                errors.append(str(i) + ": operation or inputs changed")
    if stored.get("review_issues") and not errors:
        errors.append(
            "Previously blocked plan. Review again after correcting its inputs."
        )
    if data["root"] != stored["root"]:
        errors.append("Project root changed")
    if errors:
        result.update(complete=False, executable=False)
    if action == "dry-run":
        return dict(data, review=review, **result)
    if not result["executable"]:
        raise ValueError("; ".join(errors) or "No included operations")
    root = safe(data["root"])
    cid = uuid.uuid4().hex
    backup = safe(path.parent / "changes" / cid)
    backup.mkdir(parents=True)
    pairs = [
        (m.local(root, x["from"]), m.local(root, x["to"]), x["sha"])
        for x in data["operations"]
    ]
    for index, (p, q, h) in enumerate(pairs):
        dest = backup / str(index)
        shutil.copy2(p, dest)
        if digest(dest) != h:
            raise ValueError("Backup mismatch")
    applied = [x["id"] for x in data["directories"] + data["operations"]]
    change = dict(
        type="reconciled",
        approval=a.get("approval"),
        change=cid,
        root=str(root),
        review=review,
        backup=str(backup),
        operations=data["operations"],
        directories=data["directories"],
        applied=applied,
        **result,
    )
    (backup / "manifest.json").write_text(json.dumps(change, indent=2), encoding="utf8")
    made = []
    moved = False
    try:
        for item in data["directories"]:
            p = m.local(root, item["path"])
            p.mkdir()
            made.append(p)
        m.execute(pairs)
        moved = True
        if any(p.exists() or m.digest(q) != h for p, q, h in pairs) or not all(
            p.is_dir() for p in made
        ):
            raise ValueError("Readback failed")
        change["verified"] = applied
        from repair import refresh

        refresh(db, key, d, d.get("locations", {}))
        m.save(db, key, "change-" + cid, change)
        entry = m.append(db, key, "evidence", change, result["source"]["entry"])
        db.commit()
    except BaseException:
        if moved:
            m.execute([(q, p, h) for p, q, h in reversed(pairs)])
        for p in reversed(made):
            p.rmdir()
        raise
    return dict(change, entry=entry)


def undo(db, key, d, c):
    root = safe(c["root"])
    dirs = [m.local(root, x["path"]) for x in c["directories"]]
    pairs = [
        (m.local(root, x["to"]), m.local(root, x["from"]), x["sha"])
        for x in reversed(c["operations"])
    ]
    owned = set(dirs) | {p for p, _, _ in pairs}
    if any(
        not p.is_dir() or any(q not in owned for q in p.iterdir()) for p in dirs
    ) or any(q.exists() or digest(p) != h for p, q, h in pairs):
        raise ValueError("Rollback drift")
    m.execute(pairs)
    try:
        for p in reversed(dirs):
            p.rmdir()
        from repair import refresh

        refresh(db, key, d, d.get("locations", {}))
        c["rolled_back"] = True
        m.save(db, key, "change-" + c["change"], c)
        result = dict(
            rollback=c["change"],
            restored=c["applied"],
            source=c["source"],
            backup=c["backup"],
        )
        entry = m.append(db, key, "evidence", result, c["source"]["entry"])
        db.commit()
    except BaseException:
        for p in dirs:
            p.mkdir(exist_ok=True)
        m.execute([(b, a, h) for a, b, h in reversed(pairs)])
        raise
    return dict(result, entry=entry)


RPC = {
    "proposal_operations": ("proposal-ops", "entry", "integer"),
    "plan_operations": ("plan", "selection", "object"),
    "dry_run_plan": ("dry-run", "review", "string"),
}


def tools():
    return [
        dict(
            name=n,
            description=desc,
            inputSchema=dict(
                type="object",
                properties={"project": {"type": "string"}, field: {"type": typ}},
                required=["project", field],
                additionalProperties=False,
            ),
        )
        for (n, (_, field, typ)), desc in zip(
            RPC.items(),
            [
                "Read ledger proposal and all extracted rows. Confirm review through CLI.",
                "Save a selection with catalog hash and decisions. Missing operations block execution.",
                "Reconcile saved plan with proposal and current files.",
            ],
        )
    ]


def rpc(path, name, args):
    action, field, _ = RPC[name]
    if set(args) != {"project", field}:
        raise ValueError("Invalid planning fields")
    return m.dispatch(path, action, **args)
