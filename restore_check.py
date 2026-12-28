"""Restore into a new file and compare every table, legacy rows and MCP views."""

from pathlib import Path
import sqlite3, subprocess, json, sys
from contextlib import closing
import smoke

base = Path(__file__).resolve().parent


def rows(file):
    with closing(sqlite3.connect(file.as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("pragma integrity_check").fetchall() == [("ok",)]
        assert not db.execute("pragma foreign_key_check").fetchall()
        return {
            n: list(
                db.execute(
                    'select * from "' + n.replace('"', '""') + '" order by rowid'
                )
            )
            for (n,) in db.execute("select name from sqlite_master where type='table'")
        }


def cmd(path):
    return [sys.executable, "-X", "utf8", str(base / "workbench.py"), "--db", str(path)]


src = (base / sys.argv[1]).resolve()
name = sys.argv[2]
if not name or name != Path(name).name or ":" in name:
    raise ValueError("Use a backup name, not a path")
(base / "backups").mkdir(exist_ok=True)
backup = base / "backups" / (name + ".backup.db")
restore = base / "backups" / (name + ".restored.db")
for c in [cmd(src) + ["backup", str(backup)], cmd(restore) + ["restore", str(backup)]]:
    subprocess.run(c, check=True)
tables = rows(src)
assert tables == rows(backup) == rows(restore)
before = base / "backups/pre03.backup.db"
if before.exists() and src == (base / "workbench.sqlite3").resolve():
    for name0, old in rows(before).items():
        assert tables[name0][: len(old)] == old
    print("Original project and ledger rows unchanged")
for key, _ in tables["projects"]:
    calls = [smoke.call("project_brief", project=key)]
    if any(x[0] == key for x in tables.get("wb03", [])):
        calls.extend(
            [
                smoke.call("project_read", project=key, view="inventory", limit=5),
                smoke.call("play_context", project=key),
            ]
        )

    def read(path):
        return list(map(smoke.data, smoke.exchange(cmd(path), calls)))

    fresh = read(restore)
    assert fresh == read(src)
    print("PASS fresh MCP", key, len(fresh[0]["ledger"]), "records")
    (base / "backups" / (name + "-" + key + ".json")).write_text(
        json.dumps(fresh[0], indent=2)
    )
print("PASS", {k: len(v) for k, v in tables.items()})
