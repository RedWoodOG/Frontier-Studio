import os, tempfile, unittest
from pathlib import Path
import housekeeping as h

class Inspection(unittest.TestCase):
    def setUp(self):
        root=tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root=Path(root.name)
    def file(self,n,body):
        p=self.root/n
        p.parent.mkdir(exist_ok=True,parents=True)
        p.write_text(body,"utf8")
        return p
    def test_identity(self):
        a=self.file("assets/item.blend","abcd")
        self.file("work/study/item.blend","abcd")
        self.file("work/study/version.blend","efgh")
        self.file("Migration/Originals/old","abcd")
        self.file("Saved/secret","abcd")
        os.link(a,self.root/"assets/link.blend")
        report=h.build(h.index(self.root),"")
        self.assertEqual(report["count"],4)
        self.assertEqual(report["groups"][0]["copies"],2)
        self.assertEqual(report["hardLinks"],1)
        self.assertEqual(len(report["groups"]),1)
        self.assertIn("identical",next(r for r in report["rows"] if "versions" in r)["versions"][0])
    def test_build(self):
        for folder in ("outputs/old","outputs/new"):
            self.file(folder+"/Windows/Example/Content/Paks/Example.utoc","marker")
            self.file(folder+"/Windows/Example.exe","body")
            self.file(folder+"/README.md","[play](Windows/Example.exe)")
        r=h.build(h.index(self.root),"")
        self.assertEqual(sum(bool(row.get("identicalTree")) for row in r["rows"]),1)
        self.assertTrue(all(row["status"]=="Linked playable" for row in r["rows"]))
    def test_study(self):
        for folder in ("outputs/SampleLevel","work/archive"):
            self.file(folder+"/Demo.uproject","project")
            self.file(folder+"/Source/a.h","same")
        self.file("work/archive/Source/extra.h","unique")
        r=h.build(h.index(self.root),"outputs/SampleLevel/Demo.uproject")
        self.assertEqual(r["rows"][0]["differences"],["work/archive/Source/extra.h"])
        self.assertEqual(r["rows"][0]["status"],"Check last use")

