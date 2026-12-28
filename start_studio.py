"""Start the public Windows build with a local, initialized ledger."""
import argparse
from contextlib import closing
from pathlib import Path
import sqlite3

def initialize():
    path = Path(__file__).resolve().with_name("workbench.sqlite3")
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS entries(
          id INTEGER PRIMARY KEY, project TEXT NOT NULL REFERENCES projects(id),
          kind TEXT NOT NULL, body TEXT NOT NULL, ref INTEGER REFERENCES entries(id),
          created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS wb03(project TEXT, name TEXT, body TEXT,
          PRIMARY KEY(project,name));
        """)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init-only", action="store_true")
    args = parser.parse_args()
    initialize()
    if not args.init_only:
        import owner
        owner.serve()
