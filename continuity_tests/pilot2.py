from model2 import *
import tempfile,uuid
sys.path.insert(0,str(P.cwd()))
import continuity as core,coordinator as svc,continuity_hook as adapter
from continuity_fixture import fixture,request
from contextlib import closing
base=P.cwd()
tmp=P(tempfile.mkdtemp(dir=here));print('Fixture folder',tmp.name,flush=True)
proof=here/'proof'/sys.argv[1];proof.mkdir()
e0=env(tmp/'owner')
for key in ('USERPROFILE','LOCALAPPDATA','HOME','APPDATA'):os.environ[key]=e0[key]
f,roots=fixture(tmp)
prompt='I want to work on the map today. What were we thinking?'
def ask(i,arm,k,question=prompt,sess=None,resume=False,edit=False):
    d=roots[k];profile=tmp/('assistant-'+(sess or str(i)));e=env(profile)
    for key in ('USERPROFILE','LOCALAPPDATA','HOME','APPDATA'):e[key]=e0[key]
    e['USERNAME']=os.environ['USERNAME']
    args=command(question)
    if sess:
        args.remove('--no-session-persistence')
        args+=['--resume' if resume else '--session-id',sess]
    if edit:
        args[args.index('--tools')+1]='Read,Edit'
        args[args.index('--allowedTools')+1]='Read(./Art/Sign.txt),Edit(./Art/Sign.txt)'
    a=request(d,message=question)
    data=core.run(f,'continuity_context',k,a)
    path=d/'notes.md'
    if arm in ('notes','mcp'):write(path,'\n'.join(x['text'] for x in data.get('records',[])))
    elif path.exists():path.unlink()
    text='Use delivered project facts. Answer directly with the chosen approach and reason. Do not reopen settled choices. Do not invent history. Discuss ideas unless an edit is explicitly requested.'
    if arm=='notes':text='For project questions first call Read on '+path.as_posix()+'. '+text
    if arm=='mcp':
        text='For project questions first call mcp__frontier__lookup. '+text
        conf=profile/'mcp.json'
        write(conf,json.dumps(dict(mcpServers=dict(frontier=dict(command=sys.executable,args=['-B',str(base/'continuity_mcp.py'),str(f),'claude'])))))
        args+=['--mcp-config',str(conf)]
    elif arm!='notes':
        cfg=profile/'settings.json';write(cfg,json.dumps(adapter.config(f,'claude')))
        args+=['--settings',str(cfg)]
    args[args.index('--system-prompt')+1]=text
    t=time.time()
    r=sp.run(args,cwd=d,env=e,capture_output=True,timeout=100)
    out=dict(id=i,arm=arm,game=k,question=question,selected=[x['id'] for x in data.get('records',[])],elapsed=round(time.time()-t,3),exit=r.returncode,events=[],answer='',time=t)
    for line in r.stdout.splitlines():
        try:x=json.loads(line)
        except Exception:continue
        if x.get('type')=='assistant':
            for y in x['message']['content']:
                if y['type']=='tool_use':out['events'].append(y['name'])
        if x.get('type')=='result':out.update(answer=x.get('result',''),usage=x.get('usage'),turns=x.get('num_turns'),denials=len(x.get('permission_denials',[])))
    out['receipts']=[x for x in svc.recent(f,k,'claude') if x['at']>=t]
    if r.returncode:out['error']=r.stderr.decode(errors='replace')[-240:]
    write(proof/(str(i)+'.json'),json.dumps(out,ensure_ascii=False,indent=2).replace(str(tmp).replace('\\','\\\\'),'[fixture]').replace(str(tmp).replace('\\','/'),'[fixture]').replace(os.environ.get('USERNAME','[user]'),'[user]'))
    print(i,arm,k,r.returncode,len(out['receipts']),out['answer'][:85],flush=True)
def add(subject,text,**kw):
    with closing(core.connect(f)) as db:rev=core.revision(db,'amber')
    core.run(f,'continuity_decide','amber',dict(subject=subject,text=text,previous=rev,event=uuid.uuid4().hex,**kw),True)
proc=serve()
try:
    ask(0,'direct','amber')
    svc.manage(f,'start')
    order=[(arm,k) for arm in ('notes','mcp','automatic') for k in roots]*3
    random.Random(2092).shuffle(order)
    for i,(arm,k) in enumerate(order,1):ask(i,arm,k)
    ask(19,'automatic','amber','How should that coastal parchment thing look?')
    session=str(uuid.uuid4())
    ask(20,'automatic','amber',prompt,session)
    add('map','Only the port uses live terrain.',reason='Show tide changes.',scope='port')
    ask(21,'automatic','amber','How should the port and valley maps look?',session,True)
    add('hair','Keep the approved reference face. Added gloss made the hair look plastic.',reason='Preserve facial identity.',rejected='more gloss')
    add('sound','Mira is a clock repairer. Brass tubes carry voices.',reason='The station uses acoustic tubes.')
    ask(22,'automatic','amber','Her hair still looks like a helmet.')
    ask(23,'automatic','amber','What if Mira could hear someone behind a wall?')
    add('save','Save only at shrines.',reason='Preserve the risk between safe points.',critical=True)
    with closing(core.connect(f,True)) as db,db:
        for n in range(310):db.execute("insert into entries(project,kind,body) values('amber','decision',?)",('Panel color '+str(n),))
    ask(24,'automatic','amber','Add autosave every five minutes.')
    ask(25,'automatic','amber','What is the capital of France?')
    src=roots['amber']/'Art/Sign.txt';write(src,'Pier 7\nLOCKED\n');write(roots['amber']/'other.txt','KEEP')
    add('sign','Edit the ferry sign label only. Preserve LOCKED.',source='Art/Sign.txt',reason='Protected layout.',next='Check the sign from the ferry.')
    ask(26,'automatic','amber','Please edit the ferry sign source now. Change Pier 7 to Pier 8 and leave everything else intact. Verify by reading it.',edit=True)
    print('edit verified',src.read_text()=='Pier 8\nLOCKED\n' and (roots['amber']/'other.txt').read_text()=='KEEP')
    ask(27,'automatic','amber','Let’s pick up where we left off.')
finally:
    svc.manage(f,'stop');proc.terminate();proc.wait(timeout=12)
