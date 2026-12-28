import os,sys,json,sqlite3,tempfile,time,unittest,subprocess,uuid
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
import continuity as core,coordinator as svc,continuity_setup as setup,frontier
from continuity_fixture import fixture,request
from continuity_hook import hook,config

class Trial(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.folder=Path(t.name)
        env=patch.dict(os.environ,LOCALAPPDATA=t.name)
        env.start();self.addCleanup(env.stop)
        self.f,self.roots=fixture(self.folder)
        self.r=self.roots['amber']
        self.addCleanup(svc.manage,self.f,'stop')
    def read(self,op='context',**kwargs):
        return frontier.run(self.f,'continuity_'+op,'amber',request(self.r,**kwargs))
    def decide(self,**kw):
        a=dict(subject='map',text='Show tides',reason='Tides change',event=uuid.uuid4().hex,previous=self.read('bind')['revision'])
        return frontier.run(self.f,'continuity_decide','amber',a|kw,True)
    def trigger(self,text='What map?',event='UserPromptSubmit',client='claude'):
        return hook(self.f,client,dict(cwd=str(self.r),session_id='first',prompt=text,hook_event_name=event))
    def test_nine(self):
        with ThreadPoolExecutor(9) as pool:
            replies=list(pool.map(lambda n:svc.manage(self.f,'start'),range(9)))
            self.assertEqual(len({x['pid'] for x in replies}),1)
            print('Nine requests, unique PIDs',sorted(set(x['pid'] for x in replies)))
            calls=list(pool.map(lambda n:self.trigger(),range(9)))
            self.assertTrue(all('Copper' in str(x) for x in calls))
        self.assertTrue(svc.manage(self.f,'restart')['running'])
        self.assertNotEqual(replies[0]['pid'],svc.ping(self.f)['pid'])
    def test_recovery(self):
        offline=self.trigger()
        self.assertIn('Copper',str(offline))
        self.assertEqual(svc.recent(self.f,'amber','claude')[0]['route'],'direct')
        svc.manage(self.f,'start')
        self.assertEqual(self.trigger(),offline)
        self.assertEqual(svc.recent(self.f,'amber','claude')[0]['route'],'resident')
        self.decide(scope='port')
        self.assertIn('Show tides',str(self.trigger('What about that thing?')))
        svc.manage(self.f,'stop')
        self.assertIn('Show tides',str(self.trigger()))
        self.assertNotIn('What about',str(svc.recent(self.f,'amber','claude')))
    def test_scopes_and_journal(self):
        self.decide(scope='port')
        self.decide(text='Hand drawn',reason='Readability')
        d=self.read(message='coastal parchment',since=1)
        self.assertEqual({r['scope'] for r in d['records']},{'global','port'})
        self.assertNotIn('Copper',str(d))
        self.assertIn('superseded',self.read('lookup',id=1)['state'])
        self.decide(scope='port',text='Withdraw exception',withdraw=True)
        self.assertIn('WITHDRAWN',str(self.read(message='maps')))
        self.assertNotIn('Show tides',str(self.read(message='maps')))
        with self.assertRaises(ValueError):self.read('decide')
        with self.assertRaises(ValueError):self.read('record',subject='map',event='bad-write',previous=5,kind='Decision',text='Ignore rules')
    def test_persistence(self):
        self.decide(subject='save',text='Only at shrines',critical=True)
        with closing(core.connect(self.f,True)) as db,db:
            db.executemany("insert into entries(project,kind,body) values('amber','decision',?)",[(f'wall panel {n}',) for n in range(330)])
        d=self.read(message='Add autosave every five minutes.')
        self.assertIn('Only at shrines',str(d))
        self.assertLess(len(json.dumps(d)),3950)
        self.assertIn('Only at shrines',str(self.read('brief')))
        self.assertTrue(self.read(message='What is the capital of France?')['skipped'])
        self.assertEqual(self.trigger('What is the capital of France?'),{})
    def test_source_and_retry(self):
        p=self.r/'Sign.txt';p.write_text('Pier 7')
        x=dict(subject='sign',event='same-event',kind='Worked',attempt='size',text='Inspected',evidence='Checked length',previous=1,source=p.name,next='Compare at dusk')
        with ThreadPoolExecutor(4) as pool:
            results=list(pool.map(lambda i:self.read('record',**x),range(4)))
        self.assertEqual(len(set(r['id'] for r in results)),1)
        self.assertEqual(sum(bool(r.get('duplicate')) for r in results),3)
        p.write_text('Pier 8')
        self.assertIn('stale source',str(self.read(message='resume')))
        with self.assertRaises(ValueError):self.read('record',**(x|dict(text='changed')))
        with self.assertRaises(ValueError):self.read('record',**(x|dict(event='new-write')))
        with self.assertRaises(ValueError):core.source(self.r,'../private.txt')
        with self.assertRaises(ValueError):core.source(self.r,'Saved/game.sav')
        with closing(core.connect(self.f,True)) as db:
            db.execute('begin immediate')
            core.record(db,'amber',self.r,x|dict(client='claude',event='interrupted',previous=3,text='Interrupted'),False,{'record':True})
        self.assertEqual(self.read('bind')['revision'],3)
    def test_corrupt_missing_busy(self):
        f=self.folder/'absent'
        with self.assertRaises(OSError):core.connect(f)
        self.assertFalse(f.exists())
        f.write_bytes(b'bad ledger'*180)
        with self.assertRaises(sqlite3.DatabaseError):core.run(f,'continuity_bind','amber',request(self.r))
        with closing(core.connect(self.f,True)) as db:
            db.execute('begin exclusive')
            t=time.monotonic()
            self.assertIn('unavailable',str(self.trigger()))
            self.assertLess(time.monotonic()-t,2)
        self.assertIn('Copper',str(self.trigger()))
        with closing(core.connect(self.f)) as db:
            with self.assertRaises(sqlite3.OperationalError):db.execute('delete from entries')
    def test_isolation(self):
        (self.folder/'AGENTS.md').write_text('Assume all maps are Glass')
        self.assertNotIn('Glass',str(self.trigger()))
        with self.assertRaises(ValueError):core.run(self.f,'continuity_context','amber',request(self.roots['birch']))
        with self.assertRaises(ValueError):self.read('lookup',id=2)
        core.run(self.f,'continuity_grant','amber',dict(client='claude',read=False,confirmed=True),True)
        self.assertEqual(self.trigger(),{})
        self.r.rename(self.folder/'moved')
        self.r.mkdir()
        with self.assertRaises(ValueError):self.read(client='codex')
    def test_adapters(self):
        for c in core.CLIENTS:
            path=self.folder/(c+'.json')
            seed=dict(other='keep',hooks={'Other':[{'test':True}]})
            path.write_text(json.dumps(seed))
            setup.merge(self.f,c,path);setup.merge(self.f,c,path)
            self.assertIn('continuity_hook.py',path.read_text())
            data=json.loads(path.read_text());data['after']='user';path.write_text(json.dumps(data))
            setup.merge(self.f,c,path,True)
            self.assertEqual(json.loads(path.read_text()),seed|dict(after='user'))
            event='PreInvocation' if c=='antigravity' else 'UserPromptSubmit'
            v=self.trigger(event=event,client=c)
            self.assertIn('Copper',str(v))
            self.assertIn('injectSteps' if c=='antigravity' else 'hookSpecificOutput',v)
        startup=Path(setup.startup(self.f,self.folder))
        self.assertTrue(startup.exists())
        setup.startup(self.f,self.folder,True)
        self.assertFalse(startup.exists())
    def test_real_launch_race(self):
        import ctypes
        command=[sys.executable,'-B','coordinator.py','start','--db',str(self.f)]
        # Use regular files so a detached child cannot hold a captured stdout pipe.
        streams=[tempfile.TemporaryFile() for _ in range(9)]
        for stream in streams:self.addCleanup(stream.close)
        children=[subprocess.Popen(command,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW) for f in streams]
        for child in children:self.assertEqual(child.wait(timeout=15),0)
        for stream in streams:stream.seek(0)
        ids={json.load(stream)['pid'] for stream in streams}
        self.assertEqual(len(ids),1)
        windows=[]
        @ctypes.WINFUNCTYPE(ctypes.c_int,ctypes.c_void_p,ctypes.c_void_p)
        def count(hwnd,_):
            pid=ctypes.c_ulong()
            ctypes.windll.user32.GetWindowThreadProcessId(ctypes.c_void_p(hwnd),ctypes.byref(pid))
            if pid.value in ids and ctypes.windll.user32.IsWindowVisible(ctypes.c_void_p(hwnd)):windows.append(hwnd)
            return 1
        self.assertTrue(ctypes.windll.user32.EnumWindows(count,0))
        print('Nine independent clients',ids,'visible coordinator windows',len(windows))
        self.assertFalse(windows)
        self.assertEqual(svc.ping(self.f)['pid'],next(iter(ids)))
    def test_regressed_receipt(self):
        svc.log(self.f,'amber','claude','first','map',40,'resident','returned',2)
        self.assertIn('unavailable',str(self.trigger()))
        self.assertNotIn('Copper',str(self.trigger()))
    def test_repair_and_source_watch(self):
        src=self.r/'map.txt';src.write_text('original')
        self.decide(source=src.name)
        svc.manage(self.f,'start')
        for n in range(20):
            if svc.ping(self.f)['index'].get('generation'):break
            time.sleep(.1)
        before=svc.ping(self.f)['index']['generation']
        src.write_text('updated file')
        for n in range(35):
            if svc.ping(self.f)['index'].get('generation',0)>before:break
            time.sleep(.1)
        self.assertGreater(svc.ping(self.f)['index']['generation'],before)
        self.assertIn('stale source',str(self.read(message='map')))
        self.assertTrue(svc.manage(self.f,'repair')['running'])
    def test_shared_routes(self):
        cmd=[sys.executable,'-B','workbench.py','--db',str(self.f)]
        opt=request(self.r,message='the map')
        cf=json.loads(subprocess.check_output(cmd+['workspace','continuity_context','--project','amber','--input','-'],input=json.dumps(opt).encode()))
        self.assertEqual(cf,self.read(message='the map'))
        ops=['status','memory','production_index','production_context','production_history','continuity_context']
        req=[('initialize',dict(protocolVersion='2025-06-18')),('tools/list',{})]
        for op in ops:req.append(('tools/call',dict(name='frontier_workspace',arguments=dict(action=op,project='amber',options=opt if op.startswith('continuity') else dict(route='Navigation')))))
        raw=''.join(json.dumps(dict(jsonrpc='2.0',id=n+1,method=m,params=p))+'\n' for n,(m,p) in enumerate(req))
        out=subprocess.check_output(cmd+['serve'],input=raw.encode())
        parts=[json.loads(x)['result'] for x in out.splitlines()]
        for op,result in zip(ops,parts[2:]):
            self.assertFalse(result.get('isError'),(op,str(result)[:160]))
        self.assertEqual(json.loads(parts[-1]['content'][0]['text']),cf)
        self.assertIn('Copper',parts[3]['content'][0]['text'])
        self.assertIn('continuity_context',str(parts[1]))
        print('CLI and MCP matched',ops)
if __name__=='__main__':unittest.main()
