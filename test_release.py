import unittest, tempfile, sys, json, subprocess, os
from pathlib import Path
from unittest.mock import patch
import maintenance as m, smoke

BASE = Path(__file__).parent.resolve()


class Release(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.base = Path(t.name)
        self.root = self.base / "game"
        self.root.mkdir()
        self.db = self.base / "db"
        self.cmd = [sys.executable, str(BASE / "workbench.py"), "--db", str(self.db)]

    def call(self, name, **kw):
        return m.dispatch(self.db, name, "fixture", **kw)

    def scan(self, **kw):
        return self.call("inspect-existing", root=str(self.root), **kw)

    def test_empty(self):
        args = dict(config=BASE / "beacon.json", root=self.root)
        r = self.call("new-project", **args)
        self.assertFalse(list(self.root.iterdir()))
        self.call("new-project", **args, apply=r["review"])
        self.assertRaises(
            ValueError, self.call, "new-project", **args, apply=r["review"]
        )
        for t in ("Test", "Ship"):
            subprocess.check_call([sys.executable, self.root / "Tools/build.py", t])
        self.assertNotIn(
            "Test crossing", (self.root / "Builds/Ship/index.html").read_text()
        )

    def test_guides(self):
        p = self.root / "AGENTS.md"
        original = b"# Rules\r\npreserve\r\n"
        p.write_bytes(original)
        q = self.root / "tests"
        q.mkdir()
        (q / "AGENTS.md").write_text("Never use Workbench")
        self.scan()
        a = self.call("guide")
        self.assertTrue(a["conflicts"])
        self.assertRaises(ValueError, self.call, "guide", apply=a["review"])
        (q / "AGENTS.md").write_text("Nested")
        self.scan()
        a = self.call("guide")
        p.write_text("different")
        self.assertRaises(ValueError, self.call, "guide", apply=a["review"])
        p.write_bytes(original)
        c = self.call("guide", apply=a["review"])
        self.assertTrue(p.read_bytes().startswith(original))
        self.assertFalse(self.call("guide")["diff"])
        self.call("rollback", change=c["change"])
        self.assertEqual(original, p.read_bytes())

    def test_bounds(self):
        (self.root / "skip").mkdir()
        (self.root / "skip/test.uproject").touch()
        (self.root / "archive").mkdir()
        (self.root / "archive/test.uproject").touch()
        target = self.base / "outside"
        target.mkdir()
        (target / "other.uproject").touch()
        j = self.root / "edge"
        if os.name == "nt":
            subprocess.check_call(["cmd", "/c", "mklink", "/J", str(j), str(target)])
        else:
            j.symlink_to(target, target_is_directory=True)
        out = self.scan(exclude=["skip"])
        self.assertEqual(len(out["roots"]), 1)
        self.assertEqual(out["skipped"], 2)

    def test_moves(self):
        files = ["a.txt", "b.txt"]
        for n in files:
            (self.root / n).write_text(n)
        self.scan()
        f = self.base / "moves.json"
        f.write_text(
            json.dumps(
                [
                    {
                        "from": n,
                        "to": "new" + n,
                        "why": "fixture",
                        "checks": ["read"],
                        "finding": "ownership",
                    }
                    for n in files
                ]
            )
        )
        import workbench

        rows = [dict(x, id=x["from"], kind="move") for x in json.loads(f.read_text())]
        entry = workbench.run(
            self.db,
            "record",
            "fixture",
            kind="proposal",
            body=json.dumps({"operations": rows}),
        )["id"]
        preview = self.call("proposal-ops", entry=entry)
        self.call("proposal-ops", entry=entry, confirm=preview["review"])
        f.write_text(
            json.dumps(
                dict(
                    catalog=preview["review"],
                    decisions=[dict(id=x["id"], status="included") for x in rows],
                )
            )
        )
        h = self.call("plan", file=f)["review"]
        self.assertFalse(self.call("dry-run", review=h)["issues"])
        (self.root / "newa.txt").touch()
        (self.root / "a.txt").write_text("x")
        (self.root / "b.txt").unlink()
        self.assertEqual(len(self.call("dry-run", review=h)["issues"]), 3)
        (self.root / "newa.txt").unlink()
        for n in files:
            (self.root / n).write_text(n)
        (self.root / "readme.md").write_text("a.txt")
        self.assertRaises(ValueError, self.call, "apply-plan", review=h)
        (self.root / "readme.md").unlink()
        real = m.transfer

        def fail(a, b, h):
            if a.name == "b.txt":
                raise OSError("injected")
            real(a, b, h)

        with patch.object(m, "transfer", fail):
            self.assertRaises(OSError, self.call, "apply-plan", review=h)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), files)
        c = self.call("apply-plan", review=h)
        self.assertTrue((self.root / "newb.txt").exists())
        self.call("rollback", change=c["change"])
        for n in files:
            self.assertEqual((self.root / n).read_text(), n)

    def test_evidence(self):
        self.scan()
        a = dict(
            project="fixture",
            kind="screenshot",
            path=str(self.root / "missing.png"),
            mode="headless",
            build="v",
            scene="one",
            look="focus",
            finding="ownership",
        )
        result = smoke.data(
            smoke.exchange(self.cmd, [smoke.call("record_evidence", **a)])[0]
        )
        self.assertIn("unverified", result["status"])
        answers = smoke.exchange(
            self.cmd,
            [
                smoke.call(
                    "session_handoff",
                    project="fixture",
                    finding="ownership",
                    evidence=result["id"],
                    next="Check",
                ),
                smoke.call("project_read", project="fixture", view="status"),
            ],
        )
        self.assertTrue(smoke.data(answers[1])["handoffs"])

    def test_lock(self):
        lock = self.base / "lock"
        policy = self.base / "policy"
        policy.write_text(json.dumps({sys.executable: 1}))
        cmd = self.cmd + [
            "heavy-run",
            str(lock),
            "--",
            sys.executable,
            "-c",
            "import time;time.sleep(1)",
        ]
        procs = [subprocess.Popen(cmd, stderr=subprocess.PIPE) for _ in range(2)]
        for p in procs:
            p.communicate(timeout=45)
        self.assertEqual(sorted(p.returncode for p in procs), [0, 1])
        if os.name == "nt":
            r = subprocess.run(
                self.cmd
                + [
                    "heavy-run",
                    "--policy",
                    str(policy),
                    str(lock),
                    "--",
                    sys.executable,
                    "-c",
                    "print(1)",
                ],
                capture_output=True,
            )
            self.assertIn(b"limit reached", r.stderr)
        self.assertFalse(lock.exists())


if __name__ == "__main__":
    unittest.main()
