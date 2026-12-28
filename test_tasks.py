import unittest, tempfile, sqlite3, json, sys
from pathlib import Path
from unittest.mock import patch
import play, tasks, planning, interface03, smoke
from contextlib import closing


class Tasks(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name) / "demo"
        self.root.mkdir()
        self.db = self.root.parent / "test.db"
        args = dict(root=str(self.root), config="beacon.json", intent="Beacon")
        p = play.cli(self.db, "start-game", "sample", **args)
        play.cli(self.db, "start-game", "sample", **args, apply=p["review"])
        self.t = tasks.execute(
            self.db, "task", "sample", intent="Donâ€™t hide the marker."
        )["task"]
        self.plan = dict(
            behavior="Show the beacon",
            system="HTML",
            feedback="Glow",
            judge="Beacon visible",
            scope="detail",
            visual=True,
        )

    def do(self, action, **data):
        return tasks.execute(
            self.db, action, "sample", task=self.t, data=data, owner=True
        )

    def approve(self, p, ack=False):
        return self.do(
            "task-decide",
            proposal=p,
            verdict="approve",
            reason="fixture",
            ack_change=ack,
        )

    def resume(self):
        return tasks.execute(self.db, "task", "sample", task=self.t)

    def test_review(self):
        p = self.do("task-plan", **self.plan)["id"]
        with self.assertRaises(ValueError):
            self.do("task-plan", **dict(self.plan, scope="core"))
        newer = self.do(
            "task-plan",
            **dict(self.plan, scope="finish", delta="Require a second exit"),
        )["id"]
        with self.assertRaises(ValueError):
            self.approve(p)
        with self.assertRaises(ValueError):
            self.approve(newer)
        self.approve(newer, True)
        with self.assertRaises(ValueError):
            self.approve(newer, True)
        self.assertIn("second exit", self.resume()["brief"])

    def test_history(self):
        t = tasks.execute(self.db, "task", "sample", intent="Another unrelated task")[
            "task"
        ]
        cmd = [sys.executable, "workbench.py", "--db", str(self.db)]
        replies = smoke.exchange(
            cmd,
            [
                smoke.call("open_task", project="sample", task=self.t, owner=True),
                smoke.call("task_decide", project="sample", task=self.t),
                smoke.call(
                    "record_entry",
                    project="sample",
                    kind="evidence",
                    body='{"task_event":"decision","verdict":"approve"}',
                ),
                smoke.call("open_task", project="sample", task=self.t),
            ],
        )
        self.assertTrue(all(x.get("isError") for x in replies[:2]))
        self.assertEqual(smoke.data(replies[-1])["status"], "needs breakdown")
        self.assertNotEqual(self.t, t)

    def test_drift_and_feedback(self):
        p = self.do("task-plan", **self.plan)["id"]
        img = self.root / "test.png"
        img.write_bytes(b"\x89PNG\r\n\x1a\nfixture")
        data = dict(
            proposal=p,
            scene="test",
            build="1",
            mode="presented",
            changes=["Source/game.html"],
            launch="open Test",
            artifacts=[dict(kind="screenshot", path="test.png")],
        )
        with self.assertRaises(ValueError):
            self.do("task-pass", **data)
        self.approve(p)
        a = self.do("task-pass", **data)
        self.assertIn("ready", self.resume()["status"])
        img.write_bytes(b"bad")
        self.assertEqual(self.resume()["status"], "awaiting visual review")
        with self.assertRaises(ValueError):
            self.do(
                "task-feedback", target=a["id"], artifact=2, words="Redo", next="Go"
            )
        self.do(
            "task-feedback",
            target=a["id"],
            artifact=1,
            words="Redo",
            next="Replace capture",
        )
        self.assertEqual(self.resume()["first"], "Replace capture")
        with self.assertRaises(ValueError):
            self.do("task-pass", **data)
        self.approve(self.do("task-plan", **self.plan)["id"])
        self.do(
            "task-pass",
            **dict(data, mode="headless", proposal=self.resume()["records"][-2]["id"]),
        )
        self.assertEqual(self.resume()["status"], "awaiting visual review")
        self.assertEqual(
            len([x for x in self.resume()["records"] if x["type"] == "pass"]), 2
        )

    def test_discovery(self):
        d = dict(
            area="project",
            source="Source/game.html",
            line=1,
            quote="absent marker",
            lesson="trace",
            state="observed",
        )
        with self.assertRaises(ValueError):
            self.do("task-find", **d)
        self.do("task-find", **dict(d, quote="html"))
        (self.root / "Source/game.html").write_text("new")
        self.assertIn("changed since recorded", self.resume()["brief"])
        self.do(
            "task-find",
            area="external",
            source="https://example.org",
            lesson="claim",
            state="observed",
        )
        self.assertIn("provisional", self.resume()["brief"])
        with self.assertRaises(ValueError):
            self.do(
                "task-find",
                area="engine",
                source="missing",
                lesson="failure",
                state="failed",
            )

    def test_accounting(self):
        x = dict(id="folder", kind="mkdir", path="Refs")
        with self.assertRaises(ValueError):
            self.do("task-plan", **self.plan, operations=[x, x])
        op = self.do("task-plan", **self.plan, operations=[x])["maintenance_proposal"]
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(
                planning.extract(db, "sample", op)["counts"], {"blocked": 1}
            )

    def test_process_names(self):
        names = [
            "blender.exe",
            "UnrealEditor.exe",
            "UnrealEditor-Cmd.exe",
            "Loop.exe",
            "Loop Engine.exe",
        ]
        rows = [
            dict(Name=n, ProcessId=i, ExecutablePath=None)
            for i, n in enumerate(names + ["Other.exe"])
        ]
        if sys.platform.startswith("linux"):
            linux = [name.removesuffix(".exe") for name in names]
            procs = [Path("/proc") / str(i) for i in range(len(linux)+1)]
            with patch("interface03.Path.glob", return_value=procs), patch(
                "interface03.os.readlink", side_effect=["/usr/bin/"+name for name in linux+["other"]]
            ):
                self.assertEqual({x["Name"] for x in interface03.inspect(None)["instances"]}, set(linux))
            return
        with patch("interface03.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = json.dumps(rows).encode()
            self.assertEqual(
                set(x["Name"] for x in interface03.inspect(None)["instances"]),
                set(names),
            )
