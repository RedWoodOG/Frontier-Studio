"""Project-scoped production tasks. Only indexed ledger events advance a task."""

import json, sqlite3, re
from contextlib import closing
from pathlib import Path
import maintenance as m, production, play, interface03, planning
from survey import safe, digest

RPC = {
    "open_task": "task",
    "task_breakdown": "task-plan",
    "task_discovery": "task-find",
    "task_pass": "task-pass",
}
CLI = set(RPC.values()) | {"task-decide", "task-feedback"}
FIELDS = {
    "task-plan": (
        "behavior system feedback judge visual scope",
        "existing editable runtime test main alternate performance next delta choice operations",
    ),
    "task-find": ("area source lesson state", "line quote why verify"),
    "task-pass": (
        "proposal build scene mode changes artifacts",
        "settings moment launch executable checks result",
    ),
}


def check(d, fields, optional=""):
    if not isinstance(d, dict) or set(d) - set((fields + " " + optional).split()):
        raise ValueError("Expected fields: " + fields + " / " + optional)
    for k in fields.split():
        if k not in d:
            raise ValueError("Missing " + k)
    for k, v in d.items():
        if k in ("changes", "artifacts", "operations", "checks"):
            if not isinstance(v, list):
                raise ValueError("Expected array " + k)
        elif k in ("line", "proposal"):
            if type(v) != int or v < 1:
                raise ValueError("Expected positive integer " + k)
        elif k == "visual":
            if type(v) != bool:
                raise ValueError("Expected boolean visual")
        elif not isinstance(v, str) or not v.strip():
            raise ValueError("Expected text " + k)


def local(root, name):
    p = Path(name)
    if (
        p.drive.startswith("\\")
        or (p.anchor and not p.is_absolute())
        or ":" in str(p)[len(p.drive) :]
    ):
        raise ValueError("Use a local file")
    return safe(root / p)


def file_info(root, item, required=False):
    if isinstance(item, str):
        item = {"path": item}
    check(item, "path", "note moment before")
    p = local(root, item["path"])
    stamp = digest(p) if p.is_file() else None
    if required and not stamp:
        raise ValueError("Missing file " + str(p))
    return dict(item, path=str(p), sha256=stamp)


def current(item):
    try:
        p = safe(item["path"])
    except (ValueError, OSError):
        return "unavailable or unsafe"
    if not item.get("sha256") or not p.is_file():
        return "unavailable or unverified"
    return "matched" if digest(p) == item["sha256"] else "changed since recorded"


def latest(rows, event):
    return next((r for r in reversed(rows) if r["type"] == event), None)


def state(rows):
    key = next(r for r in reversed(rows) if r["type"] not in ("discovery", "relink"))
    return {
        "start": "needs breakdown",
        "plan": "owner review",
        "decision": key.get("verdict"),
        "pass": key.get("review"),
        "feedback": "owner accepted" if key.get("accepted") else "revision requested",
    }[key["type"]]


def discovery(root, d):
    if d["area"] not in ("project", "engine", "external") or d["state"] not in (
        "observed",
        "failed",
        "provisional",
    ):
        raise ValueError("Invalid discovery category")
    if d["state"] == "failed" and not d.get("why"):
        raise ValueError("Explain the failure")
    if re.match(r"https?://", d["source"]):
        return dict(d, support="provisional. URL not checked by Workbench")
    src = file_info(root, d["source"])
    if src["sha256"] and "line" in d:
        with open(src["path"], encoding="utf-8-sig") as f:
            line = next((s for i, s in enumerate(f, 1) if i == d["line"]), None)
        if not line or d.get("quote", "") not in line:
            raise ValueError("Source line or quote mismatch")
        src["excerpt"] = line.strip()[:300]
    elif "quote" in d:
        raise ValueError("A quote needs an available source and line")
    return dict(
        d,
        file=src,
        support="file fingerprinted. Interpretation reported by builder"
        if src["sha256"]
        else "provisional. Source unavailable",
    )


def capture(root, d, plan):
    d = dict(d, artifacts=list(d["artifacts"]))
    if d["mode"] not in ("headless", "presented"):
        raise ValueError("Specify presented or headless")
    if "executable" in d:
        d["binary"] = file_info(root, d["executable"], True)
    elif "launch" not in d:
        raise ValueError("Supply executable or launch")
    d["changes"] = [file_info(root, x, True) for x in d["changes"]]
    if not all(isinstance(x, str) and x.strip() for x in d.get("checks", [])):
        raise ValueError("List the open checks")
    for i, x in enumerate(d["artifacts"]):
        check(x, "path kind", "moment mode")
        d["artifacts"][i] = m.artifact(
            dict(
                path=str(local(root, x["path"])),
                kind=x["kind"],
                mode=x.get("mode", d["mode"]),
                scene=d["scene"],
                build=d["build"],
                look=x.get("moment", d.get("moment", "whole file")),
            )
        )
    visual = plan["visual"] or any(x["visual"] for x in d["artifacts"])
    return dict(d, visual=visual, review=review(d, visual))


def review(d, visual):
    if visual:
        if not any(
            a["visual"]
            and a["mode"] == "presented"
            and a.get("sha256")
            and a.get("now", "matched") == "matched"
            for a in d["artifacts"]
        ):
            return "awaiting visual review"
        return "presented capture ready for review"
    return "nonvisual review pending"


def scope(p, case):
    return {
        k: case.get(k, p.get(k))
        for k in ("milestone", "finish", "endpoint", "acceptance", "boundary")
    } | {"project_decision": p["decision"]}


def record(db, key, task, kind, event, body, ref=None):
    i = m.append(
        db, key, kind, dict(task_event=event, task=task, data=body), ref or task
    )
    db.execute("insert into task_events values (?,?)", (task or i, i))
    return i


def history(db, key, task=None):
    out = {}
    for t, i, b, ts in db.execute(
        "select t.task,e.id,e.body,e.created from task_events t join entries e on e.id=t.entry where e.project=? and (? is null or t.task=?) order by e.id",
        (key, task, task),
    ):
        r = json.loads(b)
        out.setdefault(t, []).append(
            dict(r["data"], id=i, type=r["task_event"], created=ts)
        )
    return out


def execute(
    path,
    action,
    project,
    task=None,
    intent=None,
    refs=None,
    preflight=False,
    data=None,
    owner=False,
):
    path = Path(path).resolve()
    with closing(sqlite3.connect(path, timeout=30)) as db, db:
        ctx = play.event(path, "play", project)
        db.execute("BEGIN IMMEDIATE")
        last = db.execute(
            "select max(entry) from play_events join entries on entry=id where project=?",
            (project,),
        ).fetchone()[0]
        if last != (ctx["history"][-1]["id"] if ctx["history"] else None):
            raise ValueError("Project context changed. Reopen task.")
        inv = m.get(db, project, "inventory")
        root = Path(inv["root"])
        db.execute(
            "create table if not exists task_events(task integer,entry integer primary key references entries(id))"
        )
        case = json.loads(
            db.execute("select data from projects where id=?", (project,)).fetchone()[0]
        )
        baseline = scope(ctx, case)
        if task is not None and (type(task) != int or task <= 0):
            raise ValueError("Invalid task")
        if action == "task":
            if intent is not None:
                if (
                    task
                    or not isinstance(intent, str)
                    or not intent.strip()
                    or (refs is not None and not isinstance(refs, list))
                ):
                    raise ValueError(
                        "Start with wording and optional reference array, or resume by ID"
                    )
                task = record(
                    db,
                    project,
                    None,
                    "evidence",
                    "start",
                    dict(intent=intent, refs=[file_info(root, x) for x in refs or []]),
                )
            elif refs is not None:
                raise ValueError("Supply references with intent")
            if not task:
                return dict(
                    project=project,
                    tasks=[
                        dict(
                            task=t,
                            intent=r[0]["intent"],
                            status=state(r),
                            last=r[-1]["id"],
                        )
                        for t, r in reversed(history(db, project).items())
                    ],
                )
        rows = history(db, project, task).get(task)
        if not rows:
            raise ValueError("Unknown task in this project")
        plan = latest(rows, "plan")
        status = state(rows)
        if action == "task":
            return brief(db, path, project, inv, ctx, baseline, rows, preflight)
        if action == "owner-preview":
            check(data, *FIELDS["task-pass"])
            if not owner or status != "owner review" or data["proposal"] != plan["id"]:
                raise ValueError("Existing preview needs a pending proposal")
            data = capture(root, data, plan)
            data["historical"] = True
            i = record(db, project, task, "evidence", "pass", data, plan["id"])
            return dict(task=task, id=i, record=data)
        if action == "owner-comparison":
            prev = latest(rows, "pass")
            if not owner or not prev or prev["id"] != data["target"]:
                raise ValueError("Select latest pass")
            for item in data["artifacts"]:
                if (
                    not item.get("sha256")
                    or current(item) != "matched"
                    or not item.get("visual")
                ):
                    raise ValueError("Need verified local comparison")
            return dict(
                id=record(db, project, task, "evidence", "discovery", data, prev["id"])
            )
        if action == "owner-relink":
            target = next(x for x in rows if x["id"] == data["target"])
            item = target[data["group"]][data["index"]]
            replace = file_info(root, data["path"], True)
            if not owner or not item["sha256"] or replace["sha256"] != item["sha256"]:
                raise ValueError("Choose the original file with identical bytes")
            data = dict(
                target=target["id"],
                group=data["group"],
                index=data["index"],
                file=replace,
            )
            return dict(
                id=record(db, project, task, "evidence", "relink", data, target["id"])
            )
        if action in FIELDS:
            check(data, *FIELDS[action])
        result = {"task": task}
        if action == "task-find":
            data = discovery(root, data)
            i = record(db, project, task, "evidence", "discovery", data)
        elif action == "task-plan":
            if data["scope"] not in ("detail", "core", "story", "scope", "finish"):
                raise ValueError("Declare scope impact")
            if (data["scope"] != "detail") != ("delta" in data):
                raise ValueError(
                    "Declare changed direction and explain delta for non-detail work"
                )
            data = dict(data, baseline=baseline, intent=rows[0]["intent"])
            terms = tokens(str(baseline)) & tokens(
                data["behavior"] + " " + data["judge"] + " " + data["feedback"]
            )
            data["fit"] = (
                "Direction change requires owner acknowledgment / " + data["delta"]
                if "delta" in data
                else "Builder declares detail. Compare shared terms "
                + ", ".join(sorted(terms)[:6])
                + " with acceptance. Confirm fit manually."
                if terms
                else "No matching milestone terms. Resolve fit before approval."
            )
            if "operations" in data:
                if not data["operations"]:
                    raise ValueError("Empty operations")
                op = m.append(
                    db, project, "proposal", {"operations": data["operations"]}, task
                )
                cat = planning.extract(db, project, op)
                if cat["issues"]:
                    raise ValueError(str(cat["issues"]))
                data["maintenance_proposal"] = op
                result["maintenance_proposal"] = op
            i = record(db, project, task, "proposal", "plan", data)
        elif action == "task-decide":
            if (
                not owner
                or status != "owner review"
                or data["proposal"] != plan["id"]
                or data["verdict"] not in ("approve", "reject")
                or not data["reason"].strip()
            ):
                raise ValueError("Owner decision needs the current proposal and reason")
            if data["verdict"] == "approve" and (
                baseline != plan["baseline"]
                or (plan.get("delta") and not data["ack_change"])
            ):
                raise ValueError("Refresh changed baseline or explicitly --ack-change")
            i = record(db, project, task, "decision", "decision", data, plan["id"])
        elif action == "task-pass":
            if (
                status != "approve"
                or data["proposal"] != plan["id"]
                or baseline != plan["baseline"]
            ):
                raise ValueError("Need current approved breakdown")
            data = capture(root, data, plan)
            i = record(
                db,
                project,
                task,
                "evidence",
                "pass",
                data,
                latest(rows, "decision")["id"],
            )
        elif action == "task-feedback":
            prev = latest(rows, "pass")
            if (
                not owner
                or not prev
                or data["target"] != prev["id"]
                or not data["words"].strip()
                or not data["next"].strip()
            ):
                raise ValueError("Owner feedback needs latest pass and next action")
            evidence = prev
            if data.get("comparison"):
                evidence = next(
                    (
                        r
                        for r in rows
                        if r["id"] == data["comparison"]
                        and r.get("target") == prev["id"]
                        and r.get("comparison_pair")
                    ),
                    None,
                )
                if not evidence:
                    raise ValueError("Unknown comparison")
            if data.get("artifact") is not None and not 1 <= data["artifact"] <= len(
                evidence["artifacts"]
            ):
                raise ValueError("Invalid artifact number")
            i = record(db, project, task, "handoff", "feedback", data, prev["id"])
        else:
            raise ValueError("Unknown task operation")
        return dict(result, id=i, record=data)


def tokens(s):
    return set(re.findall("[a-z0-9]{3,}", s.lower())) - set(
        "the you that this for and what how when with from have want should before after can are its".split()
    )


def inspect_work(inv, q):
    root = Path(inv["root"])
    words = tokens(q)
    art = bool(
        words & {"art", "bracer", "concept", "editable", "asset", "mesh", "sketch"}
    )
    method = (
        "parallel"
        if art
        else "quality"
        if words & {"performance", "camera", "quality", "visual", "fps"}
        else "reuse"
        if words & {"reuse", "system", "existing"}
        else q
    )
    guide = production.methods(inv, q)
    related = guide["related"][:4]
    where = inv["guidance"][0] if inv["guidance"] else str(root)
    first = "Trace one input to its player-visible response in the selected scene. Check existing owners before adding a system."
    proof = "Compare a successful action and a failed one against the milestone."
    lines = []

    def trace(rel, *patterns):
        p = safe(root / rel)
        if not p.is_file():
            lines.append(str(p) + " unavailable")
            return False
        src = p.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        found = True
        for pat in patterns:
            hit = next(((i, s) for i, s in enumerate(src, 1) if pat in s), None)
            if not hit:
                lines.append(f"{p} missing marker {pat}")
                found = False
            else:
                i, s = hit
                lines.append(f"{p}:{i}  {s.strip()[:175]}")
        return found

    focus = None
    if inv["adapter"] == "Loop" and words & {
        "win",
        "won",
        "earned",
        "reopen",
        "save",
        "reward",
        "progress",
    }:
        focus = "win"
        method = "mechanic"
        where = "Start in src/main.js and src/rules.js. Regenerate loop.project.json through tools/build.cjs. Check the embedded phone page before comparing builds."
        book = trace(
            "src/main.js",
            "const result = play.g.act(",
            "book(); return true",
            "function book()",
            "if (play.booked",
            "save.coins += play.reward.coins; keep()",
            "game.save('progress'",
            "function finishLevel()",
        )
        trace("tools/build.cjs", "source('main')")
        trace("phone/web/prepare.mjs", "android/app/src/main/assets/index.html")
        first = (
            (
                "The current action appears to call book() and save directly. The older busy-gate trace may be stale. Retest before adding a second reward path."
                if book
                else "Trace the winning action to the first durable write and compare it with the animation gate."
            )
            + " Use a disposable emulator. Interrupt a winning move before the card and repeat after it."
        )
        proof = "Compare native progress and two cold launches against the delayed control. One advance and one reward, with no duplicate on replay."
    elif inv["adapter"] == "Unreal Sample Level" and words & {
        "wheel",
        "taps",
        "supplied",
        "repair",
        "water",
    }:
        focus = "wheel"
        method = "quality"
        where = "Start at the campaign Flow transition and label in SampleLevelStory.cpp. Keep WB03 and the separate settlement out of the live route."
        trace("outputs/SampleLevel/Config/DefaultEngine.ini", "GameDefaultMap=")
        trace(
            "outputs/SampleLevel/Source/SampleBlockout/Gameplay/SampleLevelStory.cpp",
            "SetStage(Flow)",
            "LOWER TAPS",
        )
        first = "Compare the dry and flowing outlet in the existing preview. Pause before the label. Ask a fresh viewer where the water went without naming the destination."
        proof = "Check from behind and side-on at player distance, muted and with sound. The player identifies the recipient before the message. A timed clip alone cannot prove that."
    elif (
        (root / "game.json").is_file()
        and (root / "Tools/build.py").is_file()
        and (root / "Editable/beacon.svg").is_file()
    ):
        where = "Editable/beacon.svg feeds Runtime/beacon.svg and Source/game.html. Use Scenes/Test/level.json first. Scenes/Ship/level.json is the main entry."
        trace(
            "Tools/build.py",
            "Editable/beacon",
            "Runtime/beacon",
            "Source/game.html",
            "level.json",
        )
        first = "Run python Tools/build.py Test here and open Builds/Test/index.html. Trace the imported graphic to the page before wiring gameplay."
        proof = "Observe the intended state change in Test. Build Ship separately and confirm the Test scene stays out."
        method = "parallel"
        focus = "web-marker"
    elif art:
        first = "Identify the editable original, runtime import and gameplay event. Test a placeholder on that event before polishing the asset."
        proof = "Trigger and cancel the action in a test scene. Compare the same cue at gameplay distance in the shipping scene."
        where = (
            " ".join(
                s
                for s in inv["guidance"]
                if tokens(s) & {"art", "editable", "bracer", "assets"}
            )
            or where
        )
    if method == "quality" and not focus:
        first = "Pick one repeatable route and one build. Capture and profile it with the same camera, hardware and settings."
        proof = "Compare the visible cue with frame-time spikes at the same moment. Leave unknown budgets open."
    if method == "reuse" and not focus:
        first = "Trace an existing caller through the runtime owner and packaging inputs. Compare its contract with the request before building another system."
        proof = "Exercise the existing and proposed use in the same build. Identify any unmet requirement."
    if not lines:
        for loc, label, excerpt in sorted(
            inv["trace"], key=lambda x: len(words & tokens(str(x))), reverse=True
        )[:4]:
            lines.append(f"Inventory, recheck {loc} ({label}) {excerpt[:100]}")
        for p in related:
            lines.append("Inferred from name, inspect " + p)
    procedures = production.methods(inv, method)["procedures"]
    if method in production.BOOK:
        procedures = {
            method: production.BOOK[method],
            "reuse" if method != "reuse" else "parallel": production.BOOK[
                "reuse" if method != "reuse" else "parallel"
            ],
        }
    if focus == "web-marker":
        procedures["parallel"] = production.card(
            "How does the graphic reach the game?",
            "Blank web import, inferred from local build inputs.",
            [
                "Keep the original in Editable. Use the existing import and inspect the generated page.",
                "Identify the state that should change its appearance. Prototype one active and one inactive state in Test before promotion.",
            ],
            "The starter embeds the SVG in the selected HTML page.",
            [
                str(root / p)
                for p in ("Tools/build.py", "Source/game.html", "Editable/beacon.svg")
            ],
            "Check both states in the browser and compare with a separate Ship build.",
            "A successful import cannot prove a visible gameplay response.",
        )
    return dict(
        first=first,
        where=where,
        proof=proof,
        lines=lines,
        methods=procedures,
        focus=focus,
    )


def rules(inv, q):
    root = Path(inv["root"])
    out = []
    for n in dict.fromkeys(["AGENTS.md", *inv["instructions"]]):
        if (
            n != "AGENTS.md"
            and str(Path(n).parent).replace("\\", "/") not in str(inv["guidance"]) + q
        ):
            continue
        p = safe(root / n)
        if not p.is_file():
            out.append(str(p) + " unavailable")
            continue
        src = p.read_text(encoding="utf-8-sig")
        if m.START in src and m.END in src:
            a, b = src.index(m.START), src.index(m.END) + len(m.END)
            src = src[:a] + "\n" * src[a:b].count("\n") + src[b:]
        items = [(i, s) for i, s in enumerate(src.splitlines(), 1) if len(s) > 30]
        words = tokens(q) | {
            "disposable",
            "personal",
            "before",
            "reviewers",
            "approval",
            "approved",
        }
        picked = sorted(
            items,
            key=lambda x: len(tokens(x[1]) & words) + 10 * ("reviewers.md" in x[1]),
            reverse=True,
        )[:2]
        out.extend(
            [f"{p}:{i} {s[:320]}" for i, s in picked]
            or [str(p) + " (read managed instructions)"]
        )
    return out


def background(db, key, q, focus):
    words = tokens(q)
    hits = []
    for i, k, b in db.execute(
        "select id,kind,body from entries where project=? and id not in (select entry from task_events) order by id desc",
        (key,),
    ):
        try:
            d = json.loads(b)
        except ValueError:
            d = {}
        if not isinstance(d, dict):
            d = {}
        if (
            "backup" in d
            or "operations" in d
            or "directories" in d
            or (
                "look" in d
                and not d.get("visual")
                and str(d.get("build", "")).startswith("Workbench")
            )
        ):
            continue
        if d.get("event") in ("continue-game", "decide", "propose", "correction"):
            continue
        score = len(words & tokens(b))
        if focus and d.get("finding") == focus and d.get("look"):
            score += 12
        if d.get("event") == "preview" and score:
            score += 6
        if focus == "win" and "force-stop" in b and "relaunch" in b:
            score += 10
        if not d and score and k == "evidence":
            score += 2
        if score:
            excerpt = (
                " ".join(
                    str(d[x])
                    for x in (
                        "build",
                        "path",
                        "look",
                        "result",
                        "lesson",
                        "next",
                        "source",
                        "response",
                    )
                    if x in d
                )
                or b
            )
            if "force-stop" in excerpt:
                excerpt = excerpt[max(0, excerpt.index("force-stop") - 100) :]
            hits.append((score, i, excerpt[:530]))
    return [{"entry": i, "excerpt": s} for _, i, s in sorted(hits, reverse=True)[:2]]


def controls(db, path, key, root, preflight):
    base = f'python -X utf8 "{Path(__file__).with_name("workbench.py")}" --db "{path}"'
    changes = []
    for (raw,) in db.execute(
        "select body from wb03 where project=? and name like 'change-%' order by rowid desc",
        (key,),
    ):
        d = json.loads(raw)
        if "before" not in d or "after" not in d:
            continue
        before = (
            d["before"] if isinstance(d["before"], dict) else {"AGENTS.md": d["before"]}
        )
        after = (
            d["after"] if isinstance(d["after"], dict) else {"AGENTS.md": d["after"]}
        )
        backed = all(
            not v
            or (
                (Path(d["backup"]) / n).is_file() and digest(Path(d["backup"]) / n) == v
            )
            for n, v in before.items()
        )
        matches = all(
            (digest(root / n) if (root / n).is_file() else None) == v
            for n, v in after.items()
        )
        changes.append(
            dict(
                backup=d["backup"],
                before=before,
                after=after,
                operations=d.get("operations", []),
                status="rolled back"
                if d.get("rolled_back")
                else "post-change and backup hashes match"
                if matches and backed
                else "drift, do not undo",
                rollback=base + f" rollback {key} " + d["change"],
            )
        )
    out = dict(
        setup=base + " check-setup " + key,
        processes=base + " processes",
        coordination="Cooperative foreground lock only. Direct executable limits use a Windows process snapshot. Wrappers, detached children and unrelated launches can bypass coordination. Leave existing sessions running.",
        heavy=base + f' heavy-run "{pathlib_lock()}" -- EXE ARGS',
        backup=base + ' backup "NEW_BACKUP.db"',
        restore=base.split(" --db ")[0] + ' --db "UNUSED.db" restore "NEW_BACKUP.db"',
        maintenance=changes,
    )
    if preflight:
        try:
            out["snapshot"] = interface03.inspect(None)
        except (ValueError, OSError, TimeoutError) as e:
            out["snapshot"] = {"warning": str(e)}
    return out


def pathlib_lock():
    return Path(__file__).with_name("heavy.lock")


def brief(db, path, key, inv, ctx, baseline, rows, preflight):
    t = rows[0]
    plan = latest(rows, "plan")
    fb = latest(rows, "feedback")
    prev = latest(rows, "pass")
    status = state(rows)
    for update in rows:
        if update["type"] == "relink":
            target = next(x for x in rows if x["id"] == update["target"])
            item = target[update["group"]][update["index"]]
            item.setdefault("original_path", item["path"])
            item["path"] = update["file"]["path"]
    for r in rows:
        for item in (
            r.get("refs", [])
            + r.get("changes", [])
            + r.get("artifacts", [])
            + [r[k] for k in ("file", "binary") if k in r]
        ):
            item["now"] = current(item)
        if r["type"] == "pass":
            r["review"] = review(r, r["visual"])
    if prev and latest(rows, "pass") == next(
        r for r in reversed(rows) if r["type"] not in ("discovery", "relink")
    ):
        status = prev["review"]
    q = t["intent"]
    w = inspect_work(
        inv,
        q
        + " "
        + " ".join(x.get("note", "") + " " + Path(x["path"]).stem for x in t["refs"]),
    )
    if not baseline.get("endpoint") and not baseline.get("boundary"):
        w["limit"] = (
            "No separate finish line recorded. Confirm it before extending the milestone."
        )
    prior = background(db, key, q, w["focus"])
    ops = controls(db, path, key, Path(inv["root"]), preflight)
    if preflight:
        try:
            ops["static"] = production.verify(inv)
        except (OSError, ValueError, KeyError) as error:
            ops["static"] = {"passed": False, "error": str(error)}
    instructions = rules(inv, q + str(plan or {}))
    past = [
        r
        for r in ctx["history"]
        if r["event"]
        in (
            "correction",
            "decide",
            "judge",
            "feedback",
            "preview",
            "deliver",
            "research",
        )
        and not r.get("superseded")
    ]
    decision = ctx["decision"]
    pending = ctx["proposal"]
    first = w["first"]
    if plan and status == "approve":
        first = plan.get("next", plan["behavior"])
    if status == "owner accepted":
        first = "Owner accepted this pass. No automatic promotion."
    if status == "revision requested":
        first = fb["next"]
    if status == "reject":
        first = "Revise the breakdown using the owner's reason."
    if status == "owner review":
        first = "Review the proposed outcome before implementation."
    if prev and status == prev["review"]:
        first = "Review pass #" + str(prev["id"]) + " and record feedback."
    if plan and plan.get("delta") and status == "owner review":
        first = (
            "Owner decision required on " + plan["scope"] + " change / " + plan["delta"]
        )
    if plan and plan["baseline"] != baseline:
        first = (
            "Project direction changed. Refresh the breakdown before implementation."
        )
    out = [
        f"# {key} / task {t['id']} / {status}",
        q,
        "",
        "**First action** " + first,
        "**Where** " + w["where"],
        "**Proof** " + (plan["judge"] if plan else w["proof"]),
        f"**Milestone** {baseline['milestone']}",
        ("**Boundary** " if baseline["boundary"] else "**Historical scope** ")
        + str(baseline["boundary"] or baseline["finish"]),
    ]
    if "limit" in w:
        out.append(w["limit"])
    if baseline["endpoint"]:
        out.append("**Finish** " + str(baseline["endpoint"]))
    out.append(
        f"Project record {key} in {path}. Root {inv['root']} ({inv['adapter']})."
    )
    out.append(
        "Project direction "
        + (
            f"#{decision['id']} {decision['verdict']} {decision.get('reason', '')}"
            if decision
            else "has no current recorded approval."
        )
    )
    if pending:
        out.append(
            f"Project proposal #{pending['id']} (separate from task authorization) "
            + pending.get("response", "")[:230]
        )
    for h in past:
        if h["event"] == "correction":
            out.append(
                f"Correction #{h['id']} supersedes #{h['supersedes']}. " + h["reason"]
            )
    if not plan:
        out.append(
            "Inspect first. Propose the smallest change only after checking reuse. Owner direction is needed before implementation."
        )
    if fb and fb.get("comparison"):
        out.append("Feedback on comparison #" + str(fb["comparison"]))
    if fb and fb.get("moment"):
        out.append("Feedback moment / " + fb["moment"])
    if fb:
        out.append(
            f"**Latest feedback #{fb['id']} on pass #{fb['target']} / artifact {fb.get('artifact') or 'whole pass'}** "
            + fb["words"]
            + f" / Keep {fb.get('keep') or 'unspecified'} / Reject {fb.get('reject') or 'unspecified'} / Next "
            + fb["next"]
        )
    for x in t["refs"]:
        out.append(
            f"Reference {x['path']} ({x['now']}) "
            + x.get("moment", "")
            + " "
            + x.get("note", "")
        )
    if w["focus"] == "win":
        out.append(
            "Treat the older busy-gate sequence in managed guidance as historical. Follow the current source trace below."
        )
    if plan:
        out.append("Scope review / " + plan.get("fit", "Review fit manually"))
        out.append("Original milestone checks / " + " | ".join(baseline["acceptance"]))
    out += ["", "## Inspect"] + w["lines"]
    for h in prior:
        out.append(f"Historical #{h['entry']} " + h["excerpt"])
    for other, events in history(db, key).items():
        if other == t["id"] or not tokens(events[0]["intent"]) & tokens(q):
            continue
        for e in events:
            if e["type"] in ("decision", "discovery", "feedback"):
                out.append(
                    f"Historical task {other} #{e['id']} / "
                    + str(e.get("verdict", e.get("state", "feedback")))
                    + " "
                    + str(e.get("reason", e.get("lesson", e.get("words", ""))))
                    + " "
                    + e.get("source", "")
                    + " "
                    + e.get("why", "")
                )
    out += ["", "## Task record"]
    for r in rows[1:]:
        tag = f"#{r['id']} "
        if r["type"] == "plan":
            out.append(
                tag
                + "Proposal / "
                + " / ".join(
                    k + " " + str(r[k])
                    for k in (
                        "behavior",
                        "system",
                        "existing",
                        "feedback",
                        "editable",
                        "runtime",
                        "test",
                        "main",
                        "alternate",
                        "performance",
                        "judge",
                        "scope",
                        "delta",
                        "choice",
                        "maintenance_proposal",
                    )
                    if k in r
                )
            )
        if r["type"] == "feedback" and r != fb:
            out.append(
                tag + f"On #{r['target']} " + r["words"] + " / Next " + r["next"]
            )
        if r["type"] == "decision":
            out.append(tag + r["verdict"] + f" #{r['proposal']} " + r["reason"])
        if r.get("comparison_pair"):
            for a in r["artifacts"]:
                out.append(
                    a["build"]
                    + " / "
                    + a["path"]
                    + " / "
                    + a["look"]
                    + " / "
                    + a["now"]
                )
        if r["type"] == "discovery":
            out.append(
                tag
                + r["state"]
                + " "
                + r["lesson"]
                + " "
                + r.get("why", "")
                + " "
                + r["source"]
                + (" line " + str(r["line"]) if "line" in r else "")
                + " / "
                + r["support"]
                + " "
                + r.get("file", {}).get("now", "")
                + " "
                + r.get("verify", "")
            )
        if r["type"] == "pass" and "binary" in r:
            out.append("Build file " + r["binary"]["path"] + " / " + r["binary"]["now"])
        if r["type"] == "pass" and r.get("historical"):
            out.append(
                "Existing isolated preview for comparison. No implementation decision was recorded."
            )
        if r["type"] == "pass":
            out.append(
                tag
                + " / ".join(
                    [
                        r["build"],
                        r["mode"],
                        r["scene"],
                        r.get("settings", "settings unspecified"),
                        r["review"],
                        r.get("result", ""),
                        r.get("launch", r.get("executable", "")),
                    ]
                )
            )
            for x in r["changes"] + r["artifacts"]:
                out.append(
                    f"- {x.get('mode', 'source')} {x['path']} ({x['now']}) "
                    + x.get("look", x.get("note", ""))
                )
            for s in r.get("checks", []):
                out.append("Open at this pass / " + s)
    examples = production.lessons(db, key, q)
    for example in examples:
        proc = example["procedure"]
        if tokens(q) & tokens(
            str(proc.get("problem", "")) + " " + str(proc.get("applies", ""))
        ) or (w["focus"] == "win" and "Loop" in str(proc.get("applies", ""))):
            out.append(
                f"Project example #{example['id']} / "
                + str(proc.get("applies", ""))
                + " / "
                + " ".join(map(str, proc.get("steps", [])))
            )
    k, card = next(iter(w["methods"].items()))
    out += [
        "",
        f"## Playbook / {k}",
        card["applies"],
        *card["steps"],
        "Historical example / " + card["example"],
        card["history"],
        card["verify"],
        "Sources (original example, see production.py BOOK / "
        + k
        + ") "
        + ", ".join(card["sources"]),
        "",
        "## Project rules",
        *instructions,
        "",
        "## Before running",
        ops["setup"],
        ops["coordination"],
        ops["processes"],
        ops["heavy"],
        ops["backup"],
    ]
    if preflight:
        out.append(
            "Static setup / "
            + (
                "passed"
                if ops["static"].get("passed")
                else "check failures in controls.static"
            )
            + " / no launch"
        )
        snap = ops["snapshot"]
        out.append(
            "Process snapshot / "
            + ", ".join(
                f"{x['Name']} PID {x['ProcessId']}" for x in snap.get("instances", [])
            )
            + " / "
            + snap.get("warning", "")
        )
    if ops["maintenance"]:
        c = ops["maintenance"][0]
        out.extend(
            [
                "Latest backup "
                + c["backup"]
                + " / "
                + ", ".join(c["before"])
                + " / "
                + c["status"],
                c["rollback"],
            ]
        )
    from studio import local

    prefs = local(db, "profile", {})
    if prefs.get("share") and prefs.get("games", {}).get(key) == inv["root"]:
        out.insert(
            2,
            "Owner preferences (self-reported, no authorization) / "
            + prefs["name"]
            + " / "
            + prefs["preferences"],
        )
    import craft
    import experience
    out.append(experience.brief(db,key,t["id"]))
    out.append(craft.task_context(db,key,t["id"]))
    return dict(
        brief="\n\n".join(x for x in out if x),
        project=key,
        task=t["id"],
        status=status,
        first=first,
        baseline=baseline,
        records=rows,
        work=w,
        project_history=past,
        project_proposal=pending,
        examples=examples,
        instructions=instructions,
        commands=inv["commands"],
        placement=inv["guidance"],
        controls=ops,
    )


def configure(commands):
    for action in sorted(CLI):
        p = commands.add_parser(
            action,
            help="Start with exact wording, list, or resume by --id"
            if action == "task"
            else "Append to production task",
        )
        p.add_argument("project")
        if action == "task":
            p.add_argument("intent", nargs="?")
            p.add_argument("--id", dest="task", type=int)
            p.add_argument("--refs")
            p.add_argument("--preflight", action="store_true")
            p.add_argument("--json", action="store_true")
            continue
        p.add_argument("task", type=int)
        if action in FIELDS:
            p.add_argument("file", help=str(FIELDS[action]))
        else:
            p.add_argument("--owner", action="store_true", required=True)
            if action == "task-decide":
                p.add_argument("proposal", type=int)
                p.add_argument("verdict", choices=["approve", "reject"])
                p.add_argument("reason")
                p.add_argument("--ack-change", action="store_true")
            else:
                p.add_argument("target", type=int)
                p.add_argument("words")
                p.add_argument("--artifact", type=int)
                for k in ("keep", "reject", "next"):
                    p.add_argument("--" + k, required=k == "next")


def cli(path, action, project, task=None, **args):
    def read(p):
        return json.loads(Path(p).read_text(encoding="utf-8-sig"))

    if action == "task":
        asjson = args.pop("json")
        if args["refs"]:
            args["refs"] = read(args["refs"])
        r = execute(path, action, project, task, **args)
        return r if asjson else r.get("brief", r)
    owner = args.pop("owner", False)
    return execute(
        path,
        action,
        project,
        task,
        data=read(args["file"]) if "file" in args else args,
        owner=owner,
    )


def tools():
    result = []
    for name, action in RPC.items():
        fields = {"project": {"type": "string"}, "task": {"type": "integer"}}
        if action == "task":
            fields.update(
                intent={"type": "string"},
                refs={
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string"},
                            "note": {"type": "string"},
                            "moment": {"type": "string"},
                        },
                        "required": ["path"],
                    },
                },
                preflight={"type": "boolean"},
            )
            desc = "List by project. Start with owner intent and optional local refs, or resume by task number. Read brief first."
        else:
            required, extra = FIELDS[action]
            props = {
                k: {
                    "type": "array"
                    if k in ("artifacts", "changes", "checks", "operations")
                    else "integer"
                    if k in ("line", "proposal")
                    else "boolean"
                    if k == "visual"
                    else "string"
                }
                for k in (required + " " + extra).split()
            }
            for k in ("operations", "artifacts", "changes", "checks"):
                if k in props:
                    props[k]["items"] = {
                        "type": "string" if k == "checks" else "object"
                    }
            for key, choices in {
                "scope": ["detail", "core", "story", "scope", "finish"],
                "area": ["project", "engine", "external"],
                "state": ["observed", "failed", "provisional"],
                "mode": ["headless", "presented"],
            }.items():
                if key in props:
                    props[key]["enum"] = choices
            if action == "task-pass":
                for key, names, needed in (
                    ("artifacts", "path kind mode moment", ["path", "kind"]),
                    ("changes", "path note before", ["path"]),
                ):
                    props[key]["items"].update(
                        properties={x: {"type": "string"} for x in names.split()},
                        required=needed,
                        additionalProperties=False,
                    )
                props["artifacts"]["items"]["properties"]["kind"]["enum"] = [
                    "video",
                    "screenshot",
                    "log",
                    "profiler",
                ]
            fields["data"] = dict(
                type="object",
                properties=props,
                required=required.split(),
                additionalProperties=False,
            )
            desc = {
                "task-plan": "Propose or revise. scope detail or core/story/scope/finish with delta. Owner decides locally.",
                "task-find": "Record project/engine/external research. State observed, provisional or failed with why. Source local path or URL.",
                "task-pass": "Attach approved pass with launch or executable. Changes use path/note. Artifacts use path/kind/moment/mode. Specify headless or presented.",
            }[action]
        result.append(
            dict(
                name=name,
                description=desc,
                inputSchema=dict(
                    type="object",
                    properties=fields,
                    required=["project"] if action == "task" else list(fields),
                    additionalProperties=False,
                ),
            )
        )
    return result


def rpc(path, name, args):
    action = RPC[name]
    if action == "task" and set(args) <= {
        "project",
        "task",
        "intent",
        "refs",
        "preflight",
    }:
        return execute(path, action, **args)
    if action != "task" and set(args) == {"project", "task", "data"}:
        return execute(path, action, **args)
    raise ValueError("Invalid task arguments")
