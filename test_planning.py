"""End-to-end checks against disposable roots, with retained read-only evidence."""

import json, sqlite3, subprocess, sys, tempfile, unittest
from contextlib import closing
from pathlib import Path
import smoke, workbench, maintenance as m

BASE = Path(__file__).resolve().parent


def filedata(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def decision(i, status="included", reason=""):
    return dict(id=i, status=status, reason=reason)


def move(i, name, to, **kw):
    return dict(
        id=i,
        kind="move",
        to=to,
        why="fixture",
        checks=["read back"],
        finding="ownership",
        **{"from": name},
        **kw,
    )


class Planning(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.base = Path(t.name)
        self.root = self.base / "game"
        self.root.mkdir()
        self.db = self.base / "db"
        self.key = "demo"
        self.cmd = [
            sys.executable,
            "-B",
            "-X",
            "utf8",
            str(BASE / "workbench.py"),
            "--db",
            str(self.db),
        ]
        for n in ["a.txt", "b.txt"]:
            (self.root / n).write_text(n)
        self.call("inspect-existing", root=str(self.root))

    def call(self, action, **kw):
        return m.dispatch(self.db, action, self.key, **kw)

    def rpc(self, tool, **kw):
        return smoke.data(
            smoke.exchange(self.cmd, [smoke.call(tool, project=self.key, **kw)])[0]
        )

    def cli(self, action, *args):
        return json.loads(
            subprocess.check_output(self.cmd + [action, self.key, *map(str, args)])
        )

    def catalog(self, ops):
        body = json.dumps(dict(operations=ops)) if isinstance(ops, list) else ops
        i = workbench.run(self.db, "record", self.key, kind="proposal", body=body)["id"]
        result = self.rpc("proposal_operations", entry=i)
        self.assertEqual(result, self.cli("proposal-ops", i))
        return self.cli("proposal-ops", i, "--confirm", result["review"])["review"]

    def prepare(self):
        return self.catalog(
            [
                dict(id="folder", kind="mkdir", path="History"),
                move("archive", "a.txt", "History/a.txt", requires=["folder"]),
                move("later", "b.txt", "new.txt"),
            ]
        )

    def test_valid(self):
        selection = dict(
            catalog=self.prepare(),
            decisions=[
                decision("archive"),
                decision("later", "deferred", "unrelated"),
                decision("folder"),
            ],
        )
        f = self.base / "selection.json"
        f.write_text(json.dumps(selection))
        p = self.cli("plan", f)
        self.assertEqual(p, self.rpc("plan_operations", selection=selection))
        self.assertEqual(p, self.rpc("preview_repair", file=str(f)))
        self.assertEqual(p, self.rpc("dry_run_plan", review=p["review"]))
        self.assertTrue(p["complete"] and p["executable"])
        self.assertEqual(p["counts"], {"included": 2, "deferred": 1})
        result = self.cli("apply-plan", p["review"])
        self.assertEqual(result["verified"], ["folder", "archive"])
        self.assertEqual((self.root / "History/a.txt").read_text(), "a.txt")
        self.assertTrue((self.root / "b.txt").is_file())
        self.assertEqual((Path(result["backup"]) / "0").read_text(), "a.txt")
        self.assertFalse(self.call("dry-run", review=p["review"])["executable"])
        self.assertEqual(
            self.cli("rollback", result["change"])["restored"], result["applied"]
        )
        self.assertFalse((self.root / "History").exists())
        self.assertEqual((self.root / "a.txt").read_text(), "a.txt")

    def test_missing_duplicate_unmet_and_reason(self):
        h = self.prepare()
        a, b, c = map(decision, ["folder", "archive", "later"])
        for choices, problem in [
            ([a, b], "later"),
            ([a, b, c, c], "duplicate decision later"),
            (
                [decision("folder", "deferred", "wait"), b, c],
                "unmet prerequisite folder",
            ),
            ([a, b, decision("later", "manual")], "later: reason required"),
        ]:
            p = self.call("plan", selection=dict(catalog=h, decisions=choices))
            self.assertEqual(p["total"], 3)
            self.assertFalse(p["complete"])
            self.assertIn(
                problem, str(self.call("dry-run", review=p["review"])["issues"])
            )
            self.assertRaisesRegex(
                ValueError, problem, self.call, "apply-plan", review=p["review"]
            )
        self.assertEqual(len(list(self.root.iterdir())), 2)

    def test_tamper(self):
        h = self.prepare()
        p = self.call(
            "plan",
            selection=dict(
                catalog=h,
                decisions=[decision(i) for i in ["folder", "archive", "later"]],
            ),
        )
        with closing(sqlite3.connect(self.db)) as conn, conn:
            key = "plan-" + p["review"]
            data = m.get(conn, self.key, key)
            data["selection"]["decisions"].pop()
            m.save(conn, self.key, key, data)
        self.assertRaisesRegex(
            ValueError, "later", self.call, "apply-plan", review=p["review"]
        )

    def test_groups_and_missing_directory(self):
        h = self.catalog(
            [
                move("a", "a.txt", "sub/a.txt", group="pair"),
                move("b", "b.txt", "sub/b.txt", group="pair"),
            ]
        )
        for choices, problem in [
            ([decision("a"), decision("b", "manual", "wait")], "partial atomic group"),
            ([decision("a"), decision("b")], "missing parent"),
        ]:
            p = self.call("plan", selection=dict(catalog=h, decisions=choices))
            self.assertRaisesRegex(
                ValueError, problem, self.call, "apply-plan", review=p["review"]
            )

    def test_invalid_inventory(self):
        for operations, reason in [
            ([dict(id="x"), dict(id="x")], "duplicate proposal ID x"),
            ([dict(id="y", requires=["lost"])], "unknown prerequisite lost"),
            ([dict(id="a", requires=["b"]), dict(id="b", requires=["a"])], "cycle"),
        ]:
            i = workbench.run(
                self.db,
                "record",
                self.key,
                kind="proposal",
                body=json.dumps({"operations": operations}),
            )["id"]
            preview = self.call("proposal-ops", entry=i)
            self.assertRaisesRegex(
                ValueError,
                reason,
                self.call,
                "proposal-ops",
                entry=i,
                confirm=preview["review"],
            )

    def test_unlinked_list(self):
        draft = self.call("plan", selection=[move("a", "a.txt", "new.txt")])
        self.assertFalse(draft["executable"])
        self.assertEqual(draft["counts"], {"blocked": 1})

    def test_prose_review(self):
        entry = workbench.run(
            self.db,
            "record",
            self.key,
            kind="proposal",
            body="Move two things.\nMaybe another?",
        )["id"]
        x = self.call("proposal-ops", entry=entry)
        self.assertFalse(x["confirmed"])
        self.assertEqual(x["total"], 2)
        self.assertRaises(ValueError, self.call, "plan", selection=x["selection"])
        self.assertRaises(
            ValueError, self.call, "proposal-ops", entry=entry, confirm="wrong"
        )
        self.call("proposal-ops", entry=entry, confirm=x["review"])
        x["selection"]["decisions"][0] = decision("line-1")
        self.assertFalse(self.call("plan", selection=x["selection"])["executable"])

    @unittest.skip("Requires private installation fixtures")
    def test_historical(self):
        for k, i in [("frontier", 3), ("puzzle-example", 10)]:
            self.key = k
            self.call("inspect-existing", root=str(self.root))
            body = next(
                x["body"]
                for x in filedata(BASE / "backups" / ("completed04-" + k + ".json"))[
                    "ledger"
                ]
                if x["id"] == i
            )
            original = filedata(BASE / "release03" / (k + "-plan.json"))
            old = original.pop("review")
            original.pop("issues")
            self.assertEqual(len(original["operations"]), 1)
            with closing(sqlite3.connect(self.db)) as conn, conn:
                conn.execute(
                    "INSERT INTO entries(id,project,kind,body) VALUES(?,?,?,?)",
                    (i, k, "proposal", body),
                )
                m.save(conn, k, "plan-" + old, original)
            self.assertFalse(self.cli("dry-run", old)["executable"])
            self.assertRaisesRegex(
                ValueError, "Legacy", self.call, "apply-plan", review=old
            )
            x = self.rpc("proposal_operations", entry=i)
            self.call("proposal-ops", entry=i, confirm=x["review"])
            selection = dict(
                catalog=x["review"],
                decisions=filedata(BASE / "records05" / (k + "-decisions.json")),
            )
            p = self.rpc("plan_operations", selection=selection)
            self.assertEqual(p["source"]["entry"], i)
            self.assertTrue(p["complete"])
            self.assertFalse(p["executable"])
            if i == 3:
                self.assertEqual(sum(o["kind"] == "move" for o in p["items"]), 7)
                selection["decisions"] = [decision("fw.SampleLevelStory.cpp")]
                partial = self.call("plan", selection=selection)
                self.assertRaisesRegex(
                    ValueError,
                    "fw.SampleDepths.inl",
                    self.call,
                    "apply-plan",
                    review=partial["review"],
                )
            else:
                items = {x["id"]: x for x in p["items"]}
                self.assertTrue(
                    {
                        "pm.guide",
                        "pm.link",
                        "pm.archive",
                        "pm.screenshots",
                        "pm.sums.0.17.0",
                        "pm.sums.0.18.0",
                        "pm.sums.0.18.1",
                    }
                    <= items.keys()
                )
                self.assertEqual(items["pm.pilot"]["covered_by"], "pm.archive")
                selection["decisions"] = [
                    decision("pm.pilot") if x["id"] == "pm.pilot" else x
                    for x in selection["decisions"]
                ]
                self.assertFalse(self.call("plan", selection=selection)["complete"])


if __name__ == "__main__":
    unittest.main()
