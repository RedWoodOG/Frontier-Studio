"""Preview and apply through fresh Studio processes with disposable data."""
import json, sqlite3, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import maintenance, smoke

class ProjectRoot(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.base=Path(t.name)
        self.root=self.base/'Demo game'
        self.db=self.base/'trial.db'
        self.cmd=[sys.executable,'-B','workbench.py','--db',str(self.db)]
        self.cfg=Path('beacon.json').resolve()
        self.args=dict(root=str(self.root),config=str(self.cfg))
    def rpc(self,name,fail=False,**args):
        response=smoke.exchange(self.cmd,[smoke.call(name,**args)])[0]
        if fail:
            self.assertTrue(response.get('isError'),response)
            return
        return smoke.data(response)
    def test_start_game(self):
        args=dict(project='trial',intent='Test starter',**self.args)
        view=self.rpc('start_game',**args)
        self.assertTrue(view['create_root'])
        self.assertFalse(self.root.exists())
        self.rpc('start_game',True,apply='stale',**args)
        self.assertFalse(self.root.exists())
        result=self.rpc('start_game',apply=view['review'],**args)
        self.assertTrue(result['verified'])
        subprocess.check_call([sys.executable,'Tools/build.py','Test'],cwd=self.root)
        self.assertTrue((self.root/'Builds/Test/index.html').is_file())
    def test_workspace(self):
        self.rpc('start_game',project='sample',intent='Seed',**self.args)
        # The workspace requires an initialized ledger, even with no active games.
        maintenance.dispatch(self.db,'new-project','sample',apply=self.plan()['review'],**self.args)
        self.rpc('frontier_workspace',action='configure',options=dict(style='Guided',route='Local',client='Independent',games={},confirmed=True))
        path=self.base/'Another'
        opts=dict(root=str(path),config=json.loads(self.cfg.read_text()))
        args=dict(project='next',action='new')
        view=self.rpc('frontier_workspace',options=opts,**args)
        self.assertTrue(view['create_root'])
        self.assertFalse(path.exists())
        opts.update(apply=view['review'])
        self.rpc('frontier_workspace',True,options=opts,**args)
        self.assertFalse(path.exists())
        result=self.rpc('frontier_workspace',options=dict(opts,confirmed=True),**args)
        self.assertTrue(result['verified'])
        self.assertTrue((path/'AGENTS.md').exists())
    def plan(self,**options):
        return maintenance.dispatch(self.db,'new-project','sample',**self.args,**options)
    def test_stale_and_occupied(self):
        review=self.plan()['review']
        self.root.mkdir()
        with self.assertRaises(ValueError):self.plan(apply=review)
        empty=self.plan()
        self.assertFalse(empty['create_root'])
        f=self.root/'original';f.write_text('keep')
        with self.assertRaises(ValueError):self.plan(apply=empty['review'])
        self.assertEqual(f.read_text(),'keep')
        for name in (f,self.base/'missing'/'child'):
            self.args['root']=str(name)
            with self.assertRaises(ValueError):self.plan()
    def test_rollback(self):
        for existing in (False,True):
            if existing:self.root.mkdir()
            token=self.plan()['review']
            with patch.object(maintenance,'scan',side_effect=OSError('test scan failure')):
                with self.assertRaises(OSError):self.plan(apply=token)
            self.assertEqual(existing,self.root.exists())
            if existing:self.assertEqual([],list(self.root.iterdir()))

