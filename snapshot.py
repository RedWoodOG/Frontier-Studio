"""Copy explicit files with SHA-256 verification. Never replace live paths."""

import argparse, json, shutil
from pathlib import Path
from survey import safe, digest
from maintenance import local


def copy(source, target, restore=False):
    source = safe(source)
    target = safe(target)
    if target.exists():
        raise ValueError("Use a new destination")
    if restore:
        rows = json.loads(safe(source / "manifest.json").read_text(encoding="utf8"))[
            "files"
        ]
        pairs = [
            (local(source / "files", row["name"]), row["name"], row["sha256"])
            for row in rows
        ]
    else:
        paths = json.loads(source.read_text(encoding="utf-8-sig"))
        if not isinstance(paths, dict) or not paths:
            raise ValueError("Supply a mapping from archive names to absolute files")
        pairs = []
        for name, file in paths.items():
            if not Path(file).is_absolute():
                raise ValueError("Absolute paths required")
            p = safe(file)
            if not p.is_file():
                raise ValueError("Missing " + file)
            pairs.append((p, name, digest(p)))
    dest = target if restore else target / "files"
    plan = [(p, local(dest, name), name, h) for p, name, h in pairs]
    if not plan or len({q for _, q, _, _ in plan}) != len(plan):
        raise ValueError("Invalid destinations")
    target.mkdir()
    report = []
    for p, q, n, h in plan:
        q.parent.mkdir(parents=True, exist_ok=True)
        with p.open("rb") as src, safe(q).open("xb") as out:
            shutil.copyfileobj(src, out)
        if digest(q) != h:
            raise ValueError(
                "Mismatch: " + n + ". Incomplete destination. Keep the original."
            )
        report.append(dict(name=n, source=str(p), sha256=h))
    if not restore:
        with (target / "manifest.json").open("x", encoding="utf8") as f:
            json.dump(dict(files=report), f, indent=2)
    return dict(verified=len(report), destination=str(target))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "source", help="JSON file list, or a snapshot directory with --restore"
    )
    p.add_argument("target", help="new directory under an existing parent")
    p.add_argument("--restore", action="store_true")
    print(json.dumps(copy(**vars(p.parse_args()))))
