"""All records and source fixtures in these tests are temporary."""
from pathlib import Path
import tempfile, unittest, hashlib, sqlite3
from contextlib import closing
import systems, production_guide as pg, source_review, journey, location_guide, maintenance, studio

class Workshop(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executescript('CREATE TABLE entries(id INTEGER PRIMARY KEY,project TEXT,kind TEXT,body TEXT,ref INTEGER,created TEXT DEFAULT CURRENT_TIMESTAMP); CREATE TABLE projects(id TEXT PRIMARY KEY,data TEXT);')
        maintenance.table(self.db)
        self.g=dict(root=str(self.root),name='Example',milestone='See what changed',tasks=[])
    def test_each_procedure(self):
        self.assertEqual(len(systems.TOPICS),70)
        self.assertEqual(len(set(t['method']['connect'] for t in systems.TOPICS.values())),70)
        for name,t in systems.TOPICS.items():
            with self.subTest(topic=name):
                c=pg.context(self.db,'game',self.g,name)
                v=pg.preview(c,{'answers':{}})
                self.assertGreaterEqual(len(v['steps']),3)
                self.assertIn(t['steps'][0],v['brief'])
                self.assertTrue(t['method']['output'])
    def test_result_survives_handoff(self):
        run=lambda op,**kw:pg.run(self.db,'',dict(root=''),op,dict(route='new',**kw),True)
        c=run('production_context')
        draft=dict(sampleType='piece',answers={},words={'idea':'Unedited words'},returns=[dict(label='Sheet',path='board.svg',next='Respond to touch')])
        v=run('production_preview',draft=draft)
        run('production_save',event='handoff',source=c['source'],id=c['id'],previous=0,brief=v['brief'],draft=draft)
        head=run('production_context')['handoff']
        for text in ['Unedited words','board.svg','Respond to touch','selected and cleared']:self.assertIn(text,head['brief'])
        with self.assertRaises(ValueError):
            run('production_save',event='pause',source=c['source'],id=c['id'],previous=0,brief=v['brief'],draft=draft)
    def test_guide_and_external_edit(self):
        target=self.root/'game.cpp'
        target.write_text('example')
        scan=dict(root=str(self.root),stamp='v',files={target.name:dict(hash=hashlib.sha256(b'example').hexdigest())},
                  plan=dict(stale=[],source='Demo',operations=[{'Operation':'Move','Current path':target.name}]))
        studio.store(self.db,'architecture/game',scan)
        def run(action='preview',**kw):return location_guide.run(self.db,'game',self.g,'location_'+action,kw,True)
        v=run()
        self.assertEqual(v['links'],['game.cpp'])
        run('apply',token=v['token'],confirmed=True)
        dest=self.root/'Studio Locations.md'
        old=dest.read_bytes()
        v=run(text=v['after']+'owner notes')
        run('apply',text=v['after'],token=v['token'],confirmed=True)
        run('restore',token=run()['restore'],confirmed=True)
        self.assertEqual(dest.read_bytes(),old)
        dest.write_text('external')
        with self.assertRaises(ValueError):run()
    def test_reference_triage(self):
        (self.root/'audit').mkdir()
        for name in ('audit/log.md','job.py'):(self.root/name).write_text('target.cpp')
        scan={'plan':{'operations':[{'Operation':'Move','Current path':'target.cpp'}],'refs':['audit/log.md:1:target.cpp','job.py:1:target.cpp','job.py:1:other','../outside.py:1:target.cpp','unparsed']}}
        out=list(source_review.classify(self.root,scan,{}))
        self.assertEqual([x['candidate'] for x in out],['Historical','Script','Investigate','Investigate','Investigate'])
        self.assertFalse(any(x['decision'] for x in out))
    def test_recording_note(self):
        f=self.root/'take.webm';f.write_bytes(b'one')
        pin=dict(path=str(f),entry=1,sha256=hashlib.sha256(b'one').hexdigest(),seconds=1,duration=3)
        c=dict(task=4,media=[pin])
        journey.validate_pin(c,{'pin':pin},True)
        f.write_bytes(b'two')
        with self.assertRaises(ValueError):journey.validate_pin(c,{'pin':pin},True)
    def test_keep_entry(self):
        work=journey.actions(dict(scope=['','', 'Travel'],roles=['Story'],refs=[],starter={},projectData={},known=[]),{},[dict(question='entry',effect=None,value='Keep',choice='keep')])
        self.assertEqual(work[0]['kind'],'Keep')
        self.assertNotIn('Review',work[0]['action'])
