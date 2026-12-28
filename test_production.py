from pathlib import Path
import json, tempfile, unittest, subprocess, sys
from unittest.mock import patch
import production, maintenance as m, repair, smoke


class Correction(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.p = Path(t.name)
        self.root = self.p / "Game"
        self.root.mkdir()
        self.db = self.p / "ledger.db"
        self.cmd = [sys.executable, "-X", "utf8", "workbench.py", "--db", str(self.db)]

    def scan(self):
        m.dispatch(self.db, "inspect-existing", "game", root=str(self.root))

    def spec(self, data):
        f = self.p / "fix.json"
        f.write_text(json.dumps(data))
        return lambda **kw: repair.run(self.db, "game", f, **kw)

    def test_transaction(self):
        r = self.root
        docs = {
            "README.md": "See docs.txt",
            "docs.txt": "notes",
            "AGENTS.md": "Preserve me.\n",
        }
        for n, b in docs.items():
            (r / n).write_text(b)
        self.scan()
        run = self.spec(
            dict(
                reason="history",
                directories=["Art/Concept"],
                locations={"History/new.txt": "design history"},
                edits=[dict(path="README.md", old="docs.txt", new="History/new.txt")],
                moves=[
                    {
                        "from": "docs.txt",
                        "to": "History/new.txt",
                        "why": "archive",
                        "checks": ["open README"],
                        "finding": "ownership",
                    }
                ],
            )
        )
        h = run()["review"]
        self.assertRaises(ValueError, run, apply=h)
        args = dict(apply=h, approval="fixture only")
        (r / "docs.txt").write_text("other")
        self.assertRaises(ValueError, run, **args)
        (r / "docs.txt").write_text("notes")
        with patch.object(production, "verify", side_effect=OSError("injected")):
            self.assertRaises(OSError, run, **args)
        self.assertEqual(docs, {p.name: p.read_text() for p in r.iterdir()})
        result = run(**args)
        self.assertEqual((r / "History/new.txt").read_text(), "notes")
        self.assertIn("History/new.txt", (r / "AGENTS.md").read_text(encoding="utf8"))
        self.assertEqual((r / "README.md").read_text(), "See History/new.txt")
        self.scan()
        self.assertEqual(m.dispatch(self.db, "guide", "game")["diff"], "")
        extra = r / "History/other"
        extra.write_text("keep")
        rollback = lambda: m.dispatch(
            self.db, "rollback", "game", change=result["change"]
        )
        self.assertRaises(ValueError, rollback)
        extra.unlink()
        (r / "History/new.txt").unlink()
        self.assertRaises(ValueError, rollback)
        (r / "History/new.txt").write_text("notes")
        rollback()
        self.assertEqual(docs, {p.name: p.read_text() for p in r.iterdir()})

    def test_boundaries(self):
        (self.root / "prop.uasset").touch()
        self.scan()
        run = self.spec(
            dict(
                reason="check",
                moves=[
                    {
                        "from": "prop.uasset",
                        "to": "Content/a.uasset",
                        "why": "move",
                        "checks": ["map"],
                        "finding": "ownership",
                    }
                ],
            )
        )
        plan = run()
        self.assertIn("Content Browser", plan["manual"][0]["operation"])
        self.assertRaises(ValueError, run, apply=plan["review"], approval="fixture")
        for bad in ["../out", "Migration/Originals/x", ".git/new", "Saved/stuff"]:
            self.assertRaises(
                ValueError, self.spec(dict(reason="fixture", directories=[bad]))
            )

    def test_methods(self):
        self.scan()
        import production

        m.dispatch(self.db, "guide", "game")
        proc = dict(production.BOOK["parallel"], status="failed")
        res = smoke.exchange(
            self.cmd, [smoke.call("record_procedure", project="game", procedure=proc)]
        )
        entry = smoke.data(res[0])["entry"]
        ctx = production.consult(self.db, "game", "playbook", "bracer")
        self.assertEqual(entry, ctx["project_methods"][0]["id"])
        self.assertEqual(ctx["project_methods"][0]["procedure"]["status"], "failed")
        self.assertIn("parallel", ctx["procedures"])

    def test_external(self):
        import snapshot

        f = self.p / "list.json"
        src = self.root / "art.blend"
        src.write_bytes(b"fixture")
        f.write_text(json.dumps({"art/source.blend": str(src)}))
        dest = self.p / "copied"
        other = self.p / "restored"
        snapshot.copy(f, dest)
        snapshot.copy(dest, other, True)
        self.assertEqual(src.read_bytes(), (other / "art/source.blend").read_bytes())
        self.assertRaises(ValueError, snapshot.copy, dest, other, True)
        (dest / "files/art/source.blend").write_bytes(b"changed")
        self.assertRaises(ValueError, snapshot.copy, dest, self.p / "other", True)

    def test_engine_root(self):
        (self.root / "App.uproject").write_text("{}")
        (self.root / "Source").mkdir()
        (self.root / "Source/App.Build.cs").write_text(
            'RuntimeDependencies.Add("$(ProjectDir)/route.csv", StagedFileType.NonUFS);'
        )
        self.scan()
        findings = m.dispatch(self.db, "read", "game", view="findings")
        self.assertTrue(
            any(
                f["status"] == "unresolved input" and f["path"] == "route.csv"
                for f in findings
            )
        )

    def test_interview(self):
        for engine in ["web", "unreal", "loop"]:
            r = self.p / engine
            r.mkdir()
            answers = [
                "Original",
                "explore",
                "choose",
                "story",
                "end",
                "know | discover",
                "none",
                "Windows",
                engine,
                "tools",
                "ending",
                "first scene",
                "test",
                "lighting",
                "APPLY",
            ]
            result = subprocess.run(
                self.cmd + ["onboard", engine, str(r)],
                input="\n".join(answers) + "\n",
                text=True,
                capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(
                production.consult(self.db, engine, "check-setup")["passed"]
            )
            self.assertEqual(m.dispatch(self.db, "guide", engine)["diff"], "")
            self.assertEqual((r / "Runtime").exists(), engine == "web")
            self.assertRaises(
                ValueError,
                m.dispatch,
                self.db,
                "new-project",
                "another",
                root=str(r),
                config=r / "game.json",
            )
            resp = smoke.exchange(
                self.cmd,
                [
                    smoke.call("production_help", project=engine, query="mechanic"),
                    smoke.call("check_setup", project=engine),
                ],
            )
            self.assertIn("mechanic", smoke.data(resp[0])["procedures"])
            self.assertTrue(smoke.data(resp[1])["passed"])


if __name__ == "__main__":
    unittest.main()
