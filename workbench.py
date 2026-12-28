"""Local production ledger and stdio MCP server."""

import argparse, frontier
import project_index
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys

import tasks, planning, production, operations, interface03, maintenance, play

KINDS = ("proposal", "evidence", "decision", "handoff")


def run(db_path, action, project, **args):
    if action == "init":
        case = json.loads(Path(args["file"]).read_text(encoding="utf-8"))
        for key in (
            "title",
            "milestone",
            "scope",
            "assignment",
            "acceptance",
            "sources",
        ):
            if not case.get(key):
                raise ValueError(f"Missing case field: {key}")
    with closing(sqlite3.connect(db_path)) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute(
            "CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, data TEXT NOT NULL)"
        )
        db.execute("""CREATE TABLE IF NOT EXISTS entries (
            id INTEGER PRIMARY KEY, project TEXT NOT NULL REFERENCES projects(id),
            kind TEXT NOT NULL, body TEXT NOT NULL, ref INTEGER REFERENCES entries(id),
            created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        if action == "init":
            db.execute(
                "INSERT INTO projects VALUES (?, ?)", (project, json.dumps(case))
            )
            return {"project": project, "created": True}
        row = db.execute(
            "SELECT data FROM projects WHERE id = ?", (project,)
        ).fetchone()
        if row is None:
            raise ValueError(f"Unknown project: {project}")
        db.row_factory = sqlite3.Row
        if action == "brief":
            entries = db.execute(
                "SELECT * FROM entries WHERE project = ? ORDER BY id", (project,)
            )
            return {
                "project": project,
                "case": json.loads(row[0]),
                "ledger": [dict(e) for e in entries],
                "project_guide": project_index.GUIDE,
            }
        kind, body, ref = args["kind"], args["body"], args.get("ref")
        if kind not in KINDS or not isinstance(body, str) or not body.strip():
            raise ValueError("A valid kind and nonempty body are required")
        if kind == "decision" and not args.get("owner"):
            raise ValueError(
                "An owner decision must be recorded through the CLI with --owner"
            )
        if kind == "decision" and ref is None:
            raise ValueError("An owner decision must reference a proposal")
        if ref is not None:
            target = db.execute(
                "SELECT kind FROM entries WHERE project = ? AND id = ?", (project, ref)
            ).fetchone()
            if target is None or (kind == "decision" and target["kind"] != "proposal"):
                raise ValueError("Invalid ledger reference")
        item = db.execute(
            "INSERT INTO entries (project, kind, body, ref) VALUES (?, ?, ?, ?)",
            (project, kind, body.strip(), ref),
        )
        return {"id": item.lastrowid, "kind": kind}


PROJECT = {"type": "string", "minLength": 1}
TOOLS = [frontier.TOOL,
    {
        "name": "project_brief",
        "description": "Read the milestone, evidence boundaries and chronological ledger.",
        "inputSchema": {
            "type": "object",
            "properties": {"project": PROJECT},
            "required": ["project"],
            "additionalProperties": False,
        },
    },
    {
        "name": "record_entry",
        "description": "Append a proposal, evidence or handoff. Label claimed results and include reproduction details.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": PROJECT,
                "kind": {"type": "string", "enum": ["proposal", "evidence", "handoff"]},
                "body": {"type": "string", "minLength": 1},
                "ref": {"type": "integer"},
            },
            "required": ["project", "kind", "body"],
            "additionalProperties": False,
        },
    },
]

TOOLS.extend(interface03.tools())
TOOLS.extend(play.tools())
TOOLS.extend(production.tools())
TOOLS.extend(planning.tools())
TOOLS.extend(tasks.tools())


def serve(db_path):
    initialized = False
    for line in sys.stdin:
        request_id = None
        try:
            request = json.loads(line)
            if not isinstance(request, dict) or request.get("jsonrpc") != "2.0":
                raise ValueError("Expected a JSON-RPC 2.0 request")
            request_id = request.get("id")
            method = request.get("method")
            if "id" not in request:
                continue
            params = request.get("params", {})
            if method == "initialize":
                version = params.get("protocolVersion")
                initialized = True
                result = {
                    "protocolVersion": version
                    if version
                    in ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
                    else "2025-06-18",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "game-workbench", "version": "0.4.0"},
                }
            elif method == "ping":
                result = {}
            elif not initialized:
                raise ValueError("Initialize the server first")
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                try:
                    name, args = params["name"], params.get("arguments", {})
                    if name=="frontier_workspace":
                        data=frontier.agent(db_path,**args)
                    elif name in tasks.RPC:
                        data = tasks.rpc(db_path, name, args)
                    elif name in planning.RPC:
                        data = planning.rpc(db_path, name, args)
                    elif name == "record_procedure":
                        data = production.lesson(db_path, **args)
                    elif name == "preview_repair" and set(args) == {"project", "file"}:
                        import repair

                        if not Path(args["file"]).is_absolute():
                            raise ValueError("Supply an absolute plan file")
                        data = repair.run(db_path, **args)
                    elif name in ("production_help", "check_setup"):
                        data = production.consult(
                            db_path,
                            action="playbook"
                            if name == "production_help"
                            else "check-setup",
                            **args,
                        )
                    elif name in play.RPC:
                        data = play.event(db_path, play.RPC[name], **args)
                    elif name in interface03.FIELDS:
                        data = interface03.rpc(db_path, name, args)
                    elif name == "project_brief" and set(args) == {"project"}:
                        data = run(db_path, "brief", args["project"])
                    elif name == "record_entry" and set(args) <= {
                        "project",
                        "kind",
                        "body",
                        "ref",
                    }:
                        data = run(db_path, "record", **args)
                    else:
                        raise ValueError("Unknown tool or invalid arguments")
                    result = {
                        "content": [
                            {"type": "text", "text": json.dumps(data, indent=2)}
                        ]
                    }
                except (
                    ValueError,
                    TypeError,
                    KeyError,
                    OSError,
                    sqlite3.Error,
                ) as error:
                    result = {
                        "isError": True,
                        "content": [{"type": "text", "text": str(error)}],
                    }
            else:
                print(
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "id": request_id,
                            "error": {"code": -32601, "message": "Method not found"},
                        }
                    ),
                    flush=True,
                )
                continue
            reply = {"result": result}
        except json.JSONDecodeError:
            reply = {"error": {"code": -32700, "message": "Invalid JSON"}}
        except (ValueError, TypeError, AttributeError) as error:
            reply = {"error": {"code": -32602, "message": str(error)}}
        print(json.dumps({"jsonrpc": "2.0", "id": request_id, **reply}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="workbench.sqlite3")
    commands = parser.add_subparsers(dest="action", required=True)
    front=commands.add_parser("workspace")
    front.add_argument("operation",choices=frontier.OPS,default="status",nargs="?")
    front.add_argument("--project",default="")
    front.add_argument("--input",help="JSON options file, or - for stdin")
    play.configure(commands)
    for verb, option, desc in [
        (
            "review",
            "out",
            "Export a local owner review with playable files, checks and feedback commands.",
        ),
        (
            "attach-preview",
            "source",
            "Verify and attach a trial build as evidence only. No decision is imported.",
        ),
    ]:
        c = commands.add_parser(verb, help=desc)
        c.add_argument("project")
        c.add_argument(option)
    job = commands.add_parser(
        "run-pass",
        help="Launch a local foreground build or check in the approved workspace and journal its exit.",
    )
    job.add_argument("project")
    job.add_argument("begin", type=int)
    job.add_argument("command", nargs=argparse.REMAINDER)
    init = commands.add_parser("init")
    init.add_argument("project")
    init.add_argument("file")
    commands.add_parser("brief").add_argument("project")
    record = commands.add_parser("record")
    record.add_argument("project")
    record.add_argument("kind", choices=KINDS)
    record.add_argument("body")
    record.add_argument("--ref", type=int)
    record.add_argument("--owner", action="store_true")
    commands.add_parser("serve")
    commands.add_parser("adopt").add_argument("root")
    commands.add_parser("agent-guide").add_argument("root")
    commands.add_parser("backup").add_argument("destination")
    commands.add_parser("restore").add_argument("backup")
    heavy = commands.add_parser("heavy-run")
    interface03.configure(commands)
    production.configure(commands)
    tasks.configure(commands)
    heavy.add_argument("--policy")
    heavy.add_argument("lock")
    heavy.add_argument("command", nargs=argparse.REMAINDER)
    args = vars(parser.parse_args())
    db_path, action = args.pop("db"), args.pop("action")
    if action == "serve":
        serve(db_path)
        return
    try:
        if action == "run-pass":
            sys.exit(play.run_pass(db_path, **args))
        if action=="workspace":
            src=args["input"]
            opts=json.loads(sys.stdin.read() if src=="-" else Path(src).read_text("utf-8-sig")) if src else {}
            result=frontier.agent(db_path,action=args["operation"],project=args["project"],options=opts)
        elif action in tasks.CLI:
            result = tasks.cli(db_path, action, **args)
            if isinstance(result, str):
                sys.stdout.reconfigure(encoding="utf-8")
                print(result)
                return
        elif action == "lesson":
            result = production.lesson(
                db_path,
                args["project"],
                json.loads(Path(args["file"]).read_text(encoding="utf-8-sig")),
            )
        elif action == "onboard":
            result = production.onboard(db_path, **args)
        elif action in ("playbook", "check-setup"):
            result = production.consult(db_path, action=action, **args)
            if result.get("passed") is False:
                print(json.dumps(result, indent=2))
                sys.exit(1)
        elif action == "repair":
            import repair

            result = repair.run(db_path, **args)
        elif action in ("review", "attach-preview"):
            import review

            result = (review.export if action == "review" else review.attach)(
                db_path, **dict(key=args.pop("project"), **args)
            )
        elif action in play.OPS or action == "start-game":
            result = play.cli(db_path, action, **args)
        elif action == "adopt":
            result = operations.adopt(args["root"])
        elif action == "agent-guide":
            result = operations.agent_guide(args["root"])
        elif action == "backup":
            result = operations.copy_db(db_path, args["destination"])
        elif action == "restore":
            result = operations.copy_db(args["backup"], db_path)
        elif action == "heavy-run":
            command = args["command"]
            sys.exit(
                interface03.launch(
                    args["lock"],
                    command[1:] if command[:1] == ["--"] else command,
                    args["policy"],
                )
            )
        elif action == "processes":
            result = interface03.inspect(args["policy"])
        elif action in ("init", "brief", "record"):
            result = run(db_path, action, **args)
        else:
            result = maintenance.dispatch(db_path, action, **args)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
