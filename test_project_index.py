import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import interface03
import project_index


class IndexTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.root = base / "Game"
        self.root.mkdir()
        self.db = base / "ledger.sqlite"

    def write(self, path, body=""):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf8")
        return p

    def scan(self, **options):
        return interface03.rpc(
            self.db,
            "inspect_existing",
            dict(root=str(self.root), project="demo", **options),
        )

    def read(self, view, **options):
        return interface03.rpc(
            self.db, "project_read", dict(view=view, project="demo", **options)
        )

    def test_refresh_and_exclusions(self):
        self.write("source/Hero.blend")
        self.write("ignore/secret.odin", "secret :: proc() {}")
        self.write("Saved/player.wav")
        self.write("scripts/main.odin", "handle_collision :: proc() {}")
        self.scan(exclude=["ignore"])
        report = self.read("map")
        self.assertEqual(report["coverage"]["code_files"], 1)
        self.assertEqual(
            report["system_clues"]["movement and collision"]["source"][0]["line"], 1
        )
        self.assertEqual(self.read("assets")["total"], 1)
        self.assertEqual(self.read("code", query="secret")["total"], 0)
        self.assertEqual(
            self.read("code", query="HANDLE_COLLISION")["items"][0]["line"], 1
        )
        self.write("other.wav")
        with patch.object(project_index, "build", side_effect=AssertionError):
            self.assertEqual(self.read("assets")["total"], 1)
        self.scan()
        self.assertEqual(self.read("assets")["total"], 2)
        self.assertEqual(self.read("code", query="secret")["total"], 0)

    def test_godot(self):
        self.write("nested/project.godot")
        self.write("nested/Hero.png")
        self.write(
            "nested/player.gd",
            'func move():\n load("res://hero.png")\n load("res://gone.ogg")\n load("res://Hero.png")',
        )
        self.scan()
        checks = self.read("checks")
        self.assertEqual(
            [x["kind"] for x in checks["items"]], ["case mismatch", "unresolved asset"]
        )
        self.assertEqual(
            self.read("code", query="hero.png")["items"][-1]["target"],
            "nested/Hero.png",
        )
        self.assertIn(
            "sprint", self.read("checks", query="collision")["test_prompts"][0]
        )
        self.assertEqual(self.read("status")["project_guide"], project_index.GUIDE)
        self.assertIn("menu", str(self.read("map")["review"]))

    def test_unreal(self):
        self.write("A.uproject", "{}")
        self.write("Content/Props/Box.uasset")
        self.write(
            "Source/Main.cpp",
            '#include "./Gone.h"\nvoid Actor::Jump() {\n load(TEXT("/Game/Props/Box.Box"));\n}',
        )
        self.scan()
        self.assertEqual(self.read("code", query="Actor::Jump")["items"][0]["line"], 2)
        self.assertEqual(
            self.read("code", query="Box")["items"][0]["target"],
            "Content/Props/Box.uasset",
        )
        self.assertEqual(self.read("checks")["items"][0]["kind"], "unresolved include")

    def test_guid_and_cross_project(self):
        uid = "a" * 32
        self.write("Assets/Gate.png")
        self.write("Assets/Gate.png.meta", "guid: " + uid)
        self.write("Assets/Town.unity", "ref: {guid: " + uid + "}")
        self.scan()
        self.assertEqual(
            self.read("code", query=uid)["items"][0]["target"], "Assets/Gate.png"
        )
        with self.assertRaises(ValueError):
            interface03.rpc(
                self.db, "project_read", dict(project="unknown", view="assets")
            )
        other = self.root.parent / "Other"
        other.mkdir()
        (other / "Assets").mkdir()
        (other / "Assets/Town.unity").write_text("ref: {guid: " + uid + "}")
        interface03.rpc(
            self.db, "inspect_existing", dict(project="other", root=str(other))
        )
        result = interface03.rpc(
            self.db, "project_read", dict(project="other", view="checks")
        )
        self.assertNotIn("Gate.png", json.dumps(result))
        self.assertIn("unresolved Unity GUID", result["items"][0]["kind"])

    def test_roots_and_paging(self):
        self.write("Hero.wav")
        extra = self.root.parent / "Other"
        extra.mkdir()
        (extra / "Hero.wav").write_bytes(b"")
        self.scan(extra=[str(extra)])
        result = self.read("assets", limit=1)
        self.assertEqual(result["next_offset"], 1)
        self.assertEqual(self.read("assets", offset=1)["items"][0]["root"], 1)
        self.assertEqual(self.read("assets", query="%")["total"], 0)
        self.assertRaises(ValueError, self.read, "code", offset=-1)

    def test_no_secret_text(self):
        self.write(".env", 'TOKEN="secret.png"')
        self.write(
            "code.gd",
            '# load("res://secret.png")\nvar url="https://user@example.com/secret.png"',
        )
        self.write("huge.gd", "x" * (project_index.MAX_FILE + 1))
        self.scan()
        self.assertEqual(self.read("map")["coverage"]["large_skipped"], 1)
        self.assertEqual(self.read("code", query="secret")["total"], 0)

    def test_project_priority(self):
        self.write("outputs/River/River.uproject", "{}")
        self.write("outputs/River/Source/Main.cpp", '#include "CoreMinimal.h"')
        self.write("work/old/ghost.odin", "stale :: proc() {}")
        self.write("work/old/Wheel.blend")
        self.write("vendor/lib/fake.gd", 'load("res://fake.png")')
        self.scan()
        self.assertEqual(self.read("checks")["total"], 0)
        self.assertEqual(self.read("code", query="stale")["total"], 0)
        self.assertEqual(self.read("code", query="ghost")["total"], 1)
        self.assertEqual(
            self.read("assets", query="Wheel")["items"][0]["role"],
            "historical candidate",
        )
        self.assertEqual(self.read("map")["coverage"]["include_search_path_unknown"], 1)

    def test_do_not_report_folders_or_dynamic_prefixes_as_missing_assets(self):
        self.write("Game.uproject", "{}")
        self.write(
            "create.py",
            """root='/Game/Materials'
asset='/Game/Props/Box_'+name
ref='/Game/Props/Missing.Missing'""",
        )
        self.scan()
        issues = self.read("checks")["items"]
        self.assertEqual(
            [x["expected"] for x in issues], ["Content/Props/Missing.uasset"]
        )
        self.assertEqual(self.read("code", query="dynamic prefix")["total"], 1)
