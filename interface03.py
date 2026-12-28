"""Schema shared between CLI and MCP."""

import json, os, subprocess, sys
from pathlib import Path
from maintenance import VIEWS, dispatch

FIELDS = {
    "start_game": ("start-game", "root config intent", "references apply"),
    "inspect_existing": ("inspect-existing", "root", "extra exclude"),
    "project_read": ("read", "view", "offset limit query"),
    "record_evidence": (
        "evidence",
        "path kind build scene look mode",
        "finding visual",
    ),
    "session_handoff": ("handoff", "finding evidence next", ""),
}


def tools():
    descriptions = [
        "Preview a new or empty project folder under an existing parent. Apply creates a missing folder. Supply absolute root and config JSON file paths, intent and optional references JSON file path. Only after tree review, repeat with the returned review digest as apply. This does not approve gameplay.",
        "Inventory an existing game using absolute root and optional extra and exclude path lists. Stores the survey in the database.",
        "Read map (structure and coverage), assets (locations), code (definitions and references), checks (possible broken links and gameplay test prompts), inventory, findings, status, instructions or evidence. Query by file, symbol or test topic such as collision. Use offset and limit. Refresh via inspect_existing.",
        "Record a local artifact and how to check it. Use visual=true for a visual claim.",
        "Append next action referencing an inspection finding and evidence ID.",
    ]
    result = []
    for desc, (name, (_, req, opt)) in zip(descriptions, FIELDS.items()):
        props = {}
        for k in ["project"] + req.split() + opt.split():
            props[k] = {
                "type": "integer"
                if k in ["offset", "limit", "evidence"]
                else "boolean"
                if k == "visual"
                else "string"
            }
            if k in ("extra", "exclude"):
                props[k] = {"type": "array", "items": {"type": "string"}}
            if k in ENUM:
                props[k]["enum"] = ENUM[k]
        result.append(
            dict(
                name=name,
                description=desc,
                inputSchema=dict(
                    type="object",
                    properties=props,
                    required=["project"] + req.split(),
                    additionalProperties=False,
                ),
            )
        )
    return result


ENUM = dict(
    view=VIEWS,
    kind=["screenshot", "video", "profiler", "log"],
    mode=["headless", "presented"],
)


def rpc(db, name, args):
    t = next(t for t in tools() if t["name"] == name)["inputSchema"]
    if set(t["required"]) - args.keys() or args.keys() - t["properties"].keys():
        raise ValueError("Invalid fields")
    for k, v in args.items():
        if (
            type(v)
            != dict(integer=int, boolean=bool, string=str, array=list)[
                t["properties"][k]["type"]
            ]
            or isinstance(v, list)
            and not all(isinstance(x, str) for x in v)
            or k in ENUM
            and v not in ENUM[k]
        ):
            raise ValueError("Invalid " + k)
    if name in ("start_game", "inspect_existing"):
        if any(
            not Path(args[k]).is_absolute()
            for k in ("root", "config", "references")
            if k in args
        ):
            raise ValueError("Use absolute paths")
        if name == "start_game":
            import play

            return play.cli(db, "start-game", **args)
    return dispatch(db, FIELDS[name][0], **args)


def configure(commands):
    def add(name, fields, desc):
        p = commands.add_parser(name, help=desc, description=desc)
        for k in fields.split():
            p.add_argument(k, choices=ENUM.get(k), type=int if k == "evidence" else str)
        return p

    p = add(
        "new-project",
        "project root config",
        "Preview a new game in a missing or empty folder under an existing parent. Repeat with --apply REVIEW to create it.",
    )
    p.add_argument("--apply")
    p = add(
        "inspect-existing",
        "project root",
        "Inspect an EXISTING game read-only. Store inventory in the local database.",
    )
    for opt in ["extra", "exclude"]:
        p.add_argument("--" + opt, action="append")
    p = add(
        "read",
        "project view",
        "Read a project view. Limit 0 returns the full inventory.",
    )
    p.add_argument("--limit", type=int, default=100)
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--query")
    add(
        "guide",
        "project",
        "Preview managed instructions or apply with the review hash.",
    ).add_argument("--apply")
    p = commands.add_parser(
        "proposal-ops", help="Review every ledger operation before planning."
    )
    p.add_argument("project")
    p.add_argument("entry", type=int)
    p.add_argument("--mapping", help="Line-referenced prose transcription JSON")
    p.add_argument(
        "--confirm", help="Exact extraction hash after review, not permission to apply"
    )
    add("plan", "project file", "Reconcile the reviewed catalog and every disposition.")
    add("dry-run", "project review", "Check a saved plan against the current files.")
    add(
        "apply-plan",
        "project review",
        "Explicitly execute reviewed safe document moves.",
    )
    add("rollback", "project change", "Undo a recorded change after checking hashes.")
    p = add(
        "evidence",
        "project path kind build scene look mode",
        "Attach an artifact with review instructions.",
    )
    p.add_argument("--finding")
    p.add_argument("--visual", action="store_true")
    add(
        "handoff", "project finding evidence next", "Append a finding-specific handoff."
    )
    add("processes", "", "Inspect configured process limits.").add_argument("--policy")


def policy(file):
    cfg = json.loads(
        Path(file or Path(__file__).with_name("processes.json")).read_text(
            encoding="utf-8-sig"
        )
    )
    if not cfg or any(type(v) != int or v < 1 for v in cfg.values()):
        raise ValueError("Expected process to positive limit mapping")
    return cfg


def inspect(file):
    import sys
    cfg = policy(file)
    if sys.platform.startswith("linux"):
        instances = []
        for proc in Path("/proc").glob("[0-9]*"):
            try:
                path = os.readlink(proc / "exe")
            except OSError:
                continue
            for rule in cfg:
                if path == rule or Path(path).name == rule.removesuffix(".exe"):
                    instances.append(dict(Name=Path(path).name, ProcessId=int(proc.name),
                                          ExecutablePath=path, rule=rule))
        return dict(instances=instances, limits=cfg,
                    warning="Snapshot of visible Linux processes. Detached jobs can outlive the lock.")
    if os.name != "nt":
        return {
            "warning": "Windows process inspection unavailable",
            "instances": [],
            "limits": cfg,
        }
    cmd = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-CimInstance Win32_Process -ErrorAction Stop | Select-Object Name,ProcessId,ExecutablePath | ConvertTo-Json -Compress"
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", cmd],
        capture_output=True,
        timeout=30,
    )
    if result.returncode:
        raise ValueError("Windows process query failed")
    rows = json.loads(result.stdout.decode("utf-8-sig"))
    observed = []
    for exe in cfg:
        for r in rows:
            if os.path.normcase(exe) in [
                os.path.normcase(r["Name"]),
                os.path.normcase(r.get("ExecutablePath") or ""),
            ]:
                observed.append(dict(r, rule=exe))
    return dict(
        instances=observed,
        limits=cfg,
        warning="External instances are a snapshot. Detached launchers can outlive the foreground lock. Unreadable image paths may not match.",
    )


def launch(lock, cmd, file, cwd=None):
    if not cmd:
        raise ValueError("Missing command")
    import shutil

    exe = Path(shutil.which(cmd[0]) or cmd[0]).absolute()
    try:
        handle = Path(lock).open("x")
    except FileExistsError:
        print(json.dumps(inspect(file)), file=sys.stderr, flush=True)
        raise ValueError(
            "Heavy job lock occupied. Check the owning job before retrying."
        )
    with handle as f:
        try:
            json.dump(dict(command=str(exe), pid=os.getpid()), f)
            f.flush()
            info = inspect(file)
            print(json.dumps(info), file=sys.stderr, flush=True)
            for rule, limit in info["limits"].items():
                if (
                    os.path.normcase(rule.removesuffix(".exe") if os.name == "posix" else rule)
                    in [os.path.normcase(exe.name), os.path.normcase(str(exe))]
                    and sum(x["rule"] == rule for x in info["instances"]) >= limit
                ):
                    raise ValueError("Process limit reached for " + rule)
            return subprocess.run(cmd, cwd=cwd).returncode
        finally:
            f.close()
            Path(lock).unlink()
