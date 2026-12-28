"""Exercise CLI -> MCP -> owner decision -> fresh MCP, on disposable data."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent

def exchange(command, calls):
    requests = [{"method": "initialize", "params": {"protocolVersion": "2025-06-18",
                 "capabilities": {}, "clientInfo": {"name": "smoke", "version": "1"}}},
                {"method": "notifications/initialized"}, {"method": "tools/list"}, *calls]
    wire = []
    for index, request in enumerate(requests):
        message = {"jsonrpc": "2.0", **request}
        if index != 1:
            message["id"] = index
        wire.append(json.dumps(message))
    result = subprocess.run(command + ["serve"], input="\n".join(wire) + "\n",
                            text=True, capture_output=True, check=True)
    replies = [json.loads(line) for line in result.stdout.splitlines()]
    assert len(replies) == len(requests) - 1 and not result.stderr
    assert len(replies[1]["result"]["tools"]) >= 5
    return [reply["result"] for reply in replies[2:]]

def call(name, **arguments):
    return {"method": "tools/call", "params": {"name": name, "arguments": arguments}}

def data(reply):
    assert not reply.get("isError"), reply
    return json.loads(reply["content"][0]["text"])

def main():
    proposals = {
        "frontier": "Prototype a downstream answering cue. Compare two camera angles before changing the simulation.",
        "puzzle-example": "Capture the level 11 interruption, then verify a committed win and reward survive two relaunches."
    }
    with tempfile.TemporaryDirectory() as directory:
        command = [sys.executable, str(ROOT / "workbench.py"), "--db", str(Path(directory) / "trial.sqlite3")]
        for project, proposal in proposals.items():
            subprocess.run(command + ["init", project, str(ROOT / "cases" / f"{project}.json")],
                           check=True, capture_output=True)
            brief, entry, denied = exchange(command, [
                call("project_brief", project=project),
                call("record_entry", project=project, kind="proposal", body=proposal),
                call("record_entry", project=project, kind="decision", body="Unauthorized test")
            ])
            assert data(brief)["case"]["acceptance"] and not data(brief)["ledger"]
            assert denied["isError"]
            ref = data(entry)["id"]
            subprocess.run(command + ["record", project, "decision", "Trial approval only",
                           "--ref", str(ref), "--owner"], check=True, capture_output=True)
            exchange(command, [call("record_entry", project=project, kind="handoff",
                                     body="Procedure staged. Game verification pending.", ref=ref)])
            restored = data(exchange(command, [call("project_brief", project=project)])[0])
            assert [item["kind"] for item in restored["ledger"]] == ["proposal", "decision", "handoff"]
            assert restored["ledger"][0]["body"] == proposal
            print(f"PASS {project}: fresh MCP process resumes the correct project, proposal, decision and handoff")

if __name__ == "__main__":
    main()
