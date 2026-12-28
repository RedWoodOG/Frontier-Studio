import json, tempfile, unittest, sqlite3
from pathlib import Path
import owner, operations, studio
from contextlib import closing


class Studio(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.addCleanup(setattr, owner, "DB", owner.DB)
        operations.copy_db(owner.DB, self.d / "ledger.db")
        owner.DB = self.d / "ledger.db"
        self.root = self.d / "prototype"
        self.root.mkdir()
        self.k = "prototype"
        cfg = dict(
            engine="web",
            template="blank",
            platforms=["Windows"],
            name="Example",
            mode="session",
            progression="Again",
            experience="Climb",
            boundary="One level",
            endpoint="Summit",
            milestone="Jump",
            acceptance=["Jump"],
        )
        preview = self.call("new", root=str(self.root), config=cfg)
        self.call("new", root=str(self.root), config=cfg, apply=preview["review"])

    def call(self, op, **args):
        return owner.invoke(self.k, dict(op=op, **args))

    def choose(self):
        return self.call(
            "profile",
            games={self.k: str(self.root)},
            brand="Loom",
            name="Fixture",
            preferences="Show choices",
            share=False,
        )

    def test_consent(self):
        with self.assertRaises(ValueError):
            self.call("scan")
        self.choose()
        with self.assertRaises(ValueError):
            self.call(
                "profile",
                games={self.k: "wrong root"},
                name="Fixture",
                preferences="",
                share=False,
            )
        with closing(sqlite3.connect(owner.DB)) as db:
            self.assertEqual(studio.local(db, "profile")["brand"], "Loom")
        self.assertEqual(
            self.call("discover", root=str(self.root))["found"][0]["root"],
            str(self.root),
        )

    def test_folder(self):
        self.choose()
        target = self.root / "Research"
        target.rmdir()
        r = self.call("scan")
        self.assertFalse(target.exists())
        a = dict(issue="folders", stamp=r["stamp"])
        preview = self.call("fixPreview", **a)
        self.assertEqual(preview["directories"], ["Research"])
        with self.assertRaises(ValueError):
            self.call("fixApply", review=preview["review"], approve=False, **a)
        self.assertFalse(target.exists())
        result = self.call("fixApply", review=preview["review"], approve=True, **a)
        self.assertTrue(target.exists())
        self.assertEqual(result["report"]["summary"]["counts"]["fix"], 0)
        with self.assertRaises(ValueError):
            self.call("fixApply", review=preview["review"], approve=True, **a)
        self.call("rollback", change=result["result"]["change"])
        self.assertFalse(target.exists())

    def test_drift(self):
        self.choose()
        path = self.root / "AGENTS.md"
        path.write_text("Project instructions")
        report = self.call("scan")
        a = dict(issue="guide", stamp=report["stamp"])
        p = self.call("fixPreview", **a)
        path.write_text("Later owner change")
        with self.assertRaises(ValueError):
            self.call("fixApply", review=p["review"], approve=True, **a)
        self.assertEqual(path.read_text(), "Later owner change")

    @unittest.skip("Requires private installation fixtures")
    def test_inventory_only(self):
        # Compare against the installed guide destination without retargeting the game.
        old = owner.DB
        import maintenance as m

        for k in ("frontier", "puzzle-example"):
            d = studio.live_scan(owner, k)
            with closing(sqlite3.connect(old)) as db:
                inv = m.get(db, k, "inventory")
                check = m.revise(k, inv, owner.BASE / "workbench.sqlite3")[2]
            # The temporary ledger path itself is not a live defect.
            if not check["diff"]:
                d["summary"]["counts"]["fix"] = 0
            (owner.BASE / "records08" / (k + "-actual.json")).write_text(
                json.dumps(
                    dict(summary=d["summary"], guide=check, findings=d["issues"][1:]),
                    indent=2,
                )
            )
            self.assertNotIn(str(old), check["diff"])
            print(k, d["summary"]["files"], "guide diff", len(check["diff"]))
