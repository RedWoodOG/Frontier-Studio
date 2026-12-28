"""Append-only playable passes. Only the owner CLI records decisions."""

import json, sqlite3
from contextlib import closing
from pathlib import Path
from maintenance import get, append, artifact, dispatch, table
from survey import safe, digest

# verb -> required fields, optional fields, public MCP name, help
OPS = {
    "continue-game": (
        "intent",
        "references",
        "capture_intent",
        "Start from an inspected project. Supply the player request and optional local references.",
    ),
    "play": (
        "",
        "",
        "play_context",
        "Recover current request, approval, build recipe, linked work and prior passes.",
    ),
    "research": (
        "source lesson",
        "",
        "record_research",
        "Record a local precedent or method that changed the design or verification.",
    ),
    "propose": (
        "player response check",
        "options",
        "propose_change",
        "Propose the player action, game response and acceptance check.",
    ),
    "decide": (
        "proposal verdict reason",
        "",
        "",
        "Owner only. Approve or reject a specific proposal.",
    ),
    "begin": (
        "decision workspace recipe",
        "",
        "begin_pass",
        "Claim an approved direction before editing. Name the isolated candidate and build command.",
    ),
    "deliver": (
        "begin build executable launch result next",
        "captures",
        "return_candidate",
        "Return a runnable file, checked captures, observations, limits and next action.",
    ),
    "feedback": (
        "candidate intent",
        "references",
        "reopen_change",
        "Request another pass against a recorded candidate. Previous decisions remain visible.",
    ),
    "interrupt": (
        "begin reason next",
        "",
        "interrupt_pass",
        "Record a stopped build and its recovery point.",
    ),
    "judge": (
        "candidate verdict reason",
        "",
        "",
        "Owner only. Accept or reject an actual candidate.",
    ),
}
INTS = {"proposal", "decision", "begin", "candidate"}
ARRAYS = {"references", "captures"}
RPC = {v[2]: k for k, v in OPS.items() if v[2]}


def configure(commands):
    p = commands.add_parser(
        "start-game",
        help="New game from an EMPTY directory. Review the tree and then apply.",
    )
    for field in ("project", "root", "config", "intent"):
        p.add_argument(field)
    p.add_argument("--apply")
    p.add_argument("--references")
    for act, (req, opt, rpc, helptext) in OPS.items():
        p = commands.add_parser(act, help=helptext)
        p.add_argument("project")
        for k in req.split():
            p.add_argument(k, type=int if k in INTS else str)
        for k in opt.split():
            p.add_argument("--" + k)
        if not rpc:
            p.add_argument("--owner", required=True, action="store_true")


def tools():
    for name, verb in RPC.items():
        req, opt, _, desc = OPS[verb]
        fields = {}
        for k in ["project"] + req.split() + opt.split():
            if k in ARRAYS:
                columns = (
                    ["path", "note"]
                    if k == "references"
                    else ["path", "kind", "scene", "camera", "settings", "look", "mode"]
                )
                fields[k] = dict(
                    type="array",
                    items=dict(
                        type="object",
                        properties={x: {"type": "string"} for x in columns},
                        required=columns,
                        additionalProperties=False,
                    ),
                )
            else:
                fields[k] = dict(type="integer" if k in INTS else "string")
        yield dict(
            name=name,
            description=desc,
            inputSchema=dict(
                type="object",
                properties=fields,
                required=["project"] + req.split(),
                additionalProperties=False,
            ),
        )


def validate(verb, a):
    req, opt, _, _ = OPS[verb]
    for k in req.split():
        if k not in a:
            raise ValueError("Missing " + k)
    for k, v in a.items():
        if k not in (req + " " + opt).split():
            raise ValueError("Unexpected " + k)
        if k in INTS:
            if type(v) != int:
                raise ValueError("Expected numeric " + k)
        elif k in ARRAYS:
            if not isinstance(v, list):
                raise ValueError("Expected array " + k)
            for item in v:
                if not isinstance(item, dict):
                    raise ValueError("Expected object")
                for field in (
                    ["path", "note"]
                    if k == "references"
                    else ["path", "kind", "scene", "camera", "settings", "look", "mode"]
                ):
                    if not isinstance(item.get(field), str) or not item[field].strip():
                        raise ValueError("Missing " + field)
                if k == "references":
                    p = safe(item["path"])
                    if not p.exists():
                        raise ValueError("Missing reference " + str(p))
                    item["path"] = str(p)
        elif not isinstance(v, str) or not v.strip():
            raise ValueError("Supply " + k)


def cli(dbpath, verb, project, **args):
    a = {k: v for k, v in args.items() if v is not None}
    for k in ARRAYS.intersection(a):
        a[k] = json.loads(Path(a[k]).read_text(encoding="utf-8-sig"))
    if verb == "start-game":
        request = {k: a.pop(k) for k in ["intent", "references"] if k in a}
        validate("continue-game", request)
        import maintenance

        preview = dispatch(
            dbpath, "new-project", project, root=a["root"], config=a["config"]
        )
        review = maintenance.token([preview, request])
        if not a.get("apply"):
            return dict(preview, review=review, request=request)
        if review != a["apply"]:
            raise ValueError("Stale start review")
        a["apply"] = preview["review"]
        result = dispatch(dbpath, "new-project", project, **a)
        return dict(result, intake=event(dbpath, "continue-game", project, **request))
    if verb in ("decide", "judge") and not a.pop("owner", False):
        raise ValueError("Owner action required")
    return event(dbpath, verb, project, **a)


def event(dbpath, verb, project, **a):
    validate(verb, a)
    with closing(sqlite3.connect(dbpath, timeout=30)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        table(db)
        inv = get(db, project, "inventory")
        case = json.loads(
            db.execute("select data from projects where id=?", (project,)).fetchone()[0]
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS play_events(entry INTEGER PRIMARY KEY REFERENCES entries(id))"
        )
        history = [
            dict(json.loads(body), id=i, created=ts)
            for i, body, ts in db.execute(
                "SELECT id,body,created FROM entries JOIN play_events ON entry=id WHERE project=? ORDER BY id",
                (project,),
            )
        ]

        void = {e["supersedes"] for e in history if e["event"] == "correction"}
        for e in history:
            if e["id"] in void:
                e["superseded"] = True

        def last(*names):
            return next((e for e in reversed(history) if e["event"] in names), None)

        request = last("continue-game", "feedback")
        current = [
            e
            for e in history
            if request
            and e["id"] >= request["id"]
            and not e.get("superseded")
            and e.get("decision") not in void
        ]

        def latest(*names):
            return next((e for e in reversed(current) if e["event"] in names), None)

        stage = latest(
            "continue-game",
            "feedback",
            "propose",
            "decide",
            "begin",
            "interrupt",
            "deliver",
            "judge",
        )
        stage_name = stage["event"] if stage else "none"
        if verb == "play":
            from production import methods, lessons

            return dict(
                project_methods=lessons(db, project, (request or {}).get("intent", "")),
                guidance=methods(
                    inv, (request or {}).get("intent") or case["milestone"]
                ),
                project=project,
                root=inv["root"],
                milestone=case["milestone"],
                finish=case.get("boundary", case["scope"]),
                acceptance=case["acceptance"],
                instructions=inv["instructions"],
                commands=inv["commands"],
                findings=[x["id"] for x in inv["findings"]],
                request=request,
                stage=stage_name,
                proposal=latest("propose"),
                decision=latest("decide")
                if latest("decide") and latest("decide")["verdict"] != "trial"
                else None,
                trial_only=bool(
                    latest("decide") and latest("decide")["verdict"] == "trial"
                ),
                active_pass=latest("begin"),
                candidate=last("deliver", "preview"),
                history=history,
            )
        ref = None
        kind = "evidence"
        if verb in ("continue-game", "feedback"):
            if stage_name == "begin":
                raise ValueError("Close or interrupt the active pass first")
            if verb == "feedback":
                ref = a["candidate"]
                if not any(
                    e["id"] == ref and e["event"] in ("deliver", "preview")
                    for e in history
                ):
                    raise ValueError("Unknown candidate")
                if "references" not in a and request:
                    a["references"] = request.get("references", [])
        elif not request:
            raise ValueError("Start or continue a game first")
        elif verb == "research":
            ref = request["id"]
        elif verb == "propose":
            if stage_name not in ("continue-game", "feedback", "interrupt") and not (
                stage_name == "decide" and stage["verdict"] == "reject"
            ):
                raise ValueError("Reopen the change or resolve the current direction")
            ref = request["id"]
            kind = "proposal"
        elif verb in ("decide", "judge"):
            expected = "propose" if verb == "decide" else "deliver"
            ref = a["proposal" if verb == "decide" else "candidate"]
            if (
                stage_name != expected
                or stage["id"] != ref
                or a["verdict"] not in ("approve", "reject")
            ):
                raise ValueError("Stale or invalid decision")
            kind = "decision"
        elif verb == "begin":
            ref = a["decision"]
            if (
                stage_name not in ("decide", "interrupt")
                or latest("decide")["id"] != ref
                or latest("decide")["verdict"] != "approve"
            ):
                raise ValueError("Current owner approval required")
            w = safe(a["workspace"])
            if not w.is_dir():
                raise ValueError("Missing workspace")
            a["workspace"] = str(w)
        elif verb in ("deliver", "interrupt"):
            ref = a["begin"]
            if stage_name != "begin" or stage["id"] != ref:
                raise ValueError("Pass is not active")
            if verb == "deliver":
                f = safe(a["executable"])
                if (
                    not f.is_relative_to(Path(stage["workspace"]))
                    or not f.is_file()
                    or f.stat().st_size == 0
                ):
                    raise ValueError(
                        "Candidate must be a real file inside the pass workspace"
                    )
                a.update(executable=str(f), sha256=digest(f))
                a["captures"] = [
                    artifact(dict(item, build=a["build"]))
                    for item in a.get("captures", [])
                ]
                visual = [x for x in a["captures"] if x["visual"] and x["sha256"]]
                a["visual_status"] = (
                    "presented artifact, review pending"
                    if any(x["mode"] == "presented" for x in visual)
                    else "headless only, presented check open"
                    if visual
                    else "unverified, supply screenshot or video"
                )
                a["creative"] = "pending owner judgment"
        item = dict(event=verb, **a)
        entry = append(db, project, kind, item, ref)
        db.execute("INSERT INTO play_events VALUES(?)", (entry,))
        if verb in ("deliver", "interrupt"):
            append(
                db, project, "handoff", dict(pass_entry=entry, next=a["next"]), entry
            )
        return dict(item, id=entry, ref=ref)


def run_pass(dbpath, project, begin, command):
    import interface03

    ctx = event(dbpath, "play", project)
    active = ctx["active_pass"]
    if ctx["stage"] != "begin" or active["id"] != begin:
        raise ValueError("No matching active approved pass")
    cwd = safe(active["workspace"])
    cmd = command[1:] if command[:1] == ["--"] else command
    if not cmd:
        raise ValueError("Pass a local executable and arguments")

    def log(message, ref):
        with closing(sqlite3.connect(dbpath)) as db, db:
            return append(db, project, "evidence", message, ref)

    start = log(dict(launch=cmd, workspace=str(cwd), pass_id=begin), begin)
    code = None
    try:
        code = interface03.launch(
            Path(__file__).resolve().parent / "heavy.lock", cmd, None, cwd
        )
        return code
    finally:
        log(
            dict(
                exit=code,
                pass_id=begin,
                status="interrupted or refused" if code is None else "finished",
            ),
            start,
        )
