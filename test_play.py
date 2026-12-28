import json, sys, subprocess, tempfile, unittest
from pathlib import Path
import smoke


class Workflow(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "demo"
            root.mkdir()
            cmd = [sys.executable, "workbench.py", "--db", tmp + "/data"]

            def cli(*args):
                return json.loads(subprocess.check_output(cmd + list(map(str, args))))

            def rpc(name, fail=False, **a):
                res = smoke.exchange(cmd, [smoke.call(name, project="sample", **a)])[0]
                if fail:
                    self.assertTrue(res.get("isError"))
                    return
                return smoke.data(res)

            args = ["start-game", "sample", root, "beacon.json", "walk to a beacon"]
            preview = cli(*args)
            self.assertFalse(list(root.iterdir()))
            setup = dict(
                root=str(root),
                config=str(Path("beacon.json").resolve()),
                intent=args[-1],
            )
            self.assertEqual(rpc("start_game", **setup)["review"], preview["review"])
            rpc("start_game", True, **setup, apply="stale")
            self.assertFalse(list(root.iterdir()))
            rpc("start_game", **setup, apply=preview["review"])
            rpc("inspect_existing", root=str(root), extra=[], exclude=[])
            self.assertEqual(rpc("play_context")["request"]["intent"], args[-1])
            proposal = dict(player="Walk", response="Arrive", check="Eight steps")
            pid = rpc("propose_change", **proposal)["id"]
            rpc("begin_pass", True, decision=pid, workspace=str(root), recipe="test")
            rpc("decide", True, proposal=pid, verdict="approve", reason="denied")
            cli("decide", "sample", pid, "reject", "Revise", "--owner")
            pid = rpc("propose_change", **proposal)["id"]
            decision = cli("decide", "sample", pid, "approve", "fixture", "--owner")[
                "id"
            ]
            args = dict(
                decision=decision,
                workspace=str(root),
                recipe="python Tools/build.py Ship",
            )
            begin = rpc("begin_pass", **args)["id"]
            rpc("interrupt_pass", begin=begin, reason="fixture", next="retry")
            begin = rpc("begin_pass", **args)["id"]
            subprocess.check_call([sys.executable, root / "Tools/build.py", "Ship"])
            args = dict(
                begin=begin,
                build="b1",
                executable=str(root / "Builds/Ship/index.html"),
                launch="open",
                result="built",
                next="present",
            )
            rpc("return_candidate", True, **dict(args, executable=tmp + "/absent"))
            c = rpc("return_candidate", **args)
            self.assertIn("unverified", c["visual_status"])
            cli("feedback", "sample", c["id"], "more visible")
            self.assertIsNone(rpc("play_context")["decision"])
            rpc(
                "begin_pass",
                True,
                decision=decision,
                workspace=str(root),
                recipe="stale",
            )
            self.assertEqual(rpc("play_context")["candidate"]["id"], c["id"])


if __name__ == "__main__":
    unittest.main()
