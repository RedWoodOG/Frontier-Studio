"""Non-destructive project setup and local operations."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess

GUIDE = """# Game Workbench session instructions

Start by reading this project's Workbench brief through project_brief or the CLI.
Check the referenced files against the actual project before proposing changes.
Search prior work, decisions and evidence before creating a replacement.
Keep proposals separate from owner approval and verified evidence.

For visual work, provide labeled screenshots or a short clip from the actual
player or editor view. State the build, camera, settings and what to look at.
Say when work ran headless. Capture a subsequent presented run whenever
possible. If no visual capture is possible, state the gap and what remains
unverified. A rendered preview does not prove player comprehension or feel.

Check for already-running tool instances. Prefer reuse where safe. Run new
heavy processes through Workbench heavy-run where supported and never terminate
someone else's work to make room. Save production changes and record the
outcome, evidence, and next actionable step before ending the session.
"""

def adopt(root):
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Project root must be a directory")
    names = sorted(item.name for item in root.iterdir() if item.name != ".git")
    return {"root": str(root), "top_level": names,
            "markers": [name for name in names if name.endswith((".uproject", ".godot"))
                        or name in ("ProjectSettings", "package.json", "AGENTS.md")],
            "review": ["Locate editable art, runtime assets, test and shipping content.",
                       "Trace one asset and one level to a packaged build.",
                       "For each proposed move, record source, destination, references, rollback and post-move checks."]}

def agent_guide(root):
    root = Path(root).resolve(strict=True)
    path = root / "AGENTS.md"
    if path.exists() or path.is_symlink():
        path = root / "AGENTS.workbench.proposed.md"
    with path.open("x", encoding="utf-8") as output:
        output.write(GUIDE)
    return {"written": str(path), "merge_required": path.name != "AGENTS.md"}

def copy_db(source, destination):
    source = Path(source).resolve(strict=True)
    destination = Path(destination).absolute()
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise ValueError("Source database failed integrity check")
        if not {"projects", "entries"} <= {row[0] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}:
            raise ValueError("Source is not a Workbench database")
        destination.touch(exist_ok=False)
        try:
            with closing(sqlite3.connect(destination)) as copy:
                db.backup(copy)
                if copy.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                    raise ValueError("Copied database failed integrity check")
        except BaseException:
            destination.unlink()
            raise
    return {"database": str(destination)}

def heavy_run(lock, command):
    if not command:
        raise ValueError("A command is required")
    lock = Path(lock).absolute()
    with lock.open("x", encoding="utf-8") as handle:
        json.dump({"command": command[0]}, handle)
    try:
        return subprocess.run(command, check=False).returncode
    finally:
        lock.unlink()
