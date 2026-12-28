from model2 import *
import tempfile
sys.path.insert(0,str(P.cwd()))
import continuity as core,continuity_hook as hooks
from continuity_fixture import request
tmp=P(sys.argv[1]).resolve()
f=tmp/'trial.sqlite3';d=tmp/'amber'
profile=P(tempfile.mkdtemp(dir=here))
e=env(profile)
for key in ('USERPROFILE','LOCALAPPDATA','HOME','APPDATA'):os.environ[key]=e[key]=str(tmp/'owner'/key)
e.update(USERNAME=os.environ['USERNAME'],CODEX_HOME=str(profile/'codex'),OLLAMA_PORT='17392',OLLAMA_HOST='http://127.0.0.1:17392',CODEX_OSS_BASE_URL='http://127.0.0.1:17392/v1')
code=P(e['CODEX_HOME']);code.mkdir()
assert (d/'Art/Sign.txt').read_text()=='Pier 8\nLOCKED\n' and (d/'other.txt').read_text()=='KEEP'
a=request(d,client='codex')
x=core.run(f,'continuity_bind','amber',a)
if x['revision']==318:
 core.run(f,'continuity_record','amber',a|dict(subject='sign',source='Art/Sign.txt',kind='Worked',attempt='isolated check',text='Changed Pier 7 to Pier 8. Verified label, protected line and unrelated file.',evidence='File comparison matched. No render test.',event='verify-026',previous=318,next='Check sign legibility from the ferry at dusk.'))
q='Let’s pick up where we left off.'
ctx=core.run(f,'continuity_context','amber',a|dict(message=q))
assert ctx['latest_result']['id']==319
proof=here/'proof'/'handoff';proof.mkdir()
write(proof/'cross-context2.json',json.dumps(ctx,indent=2))
proc=serve()
try:
 for mode in ('trust-check','export'):
    if mode=='trust-check':write(code/'hooks.json',json.dumps(hooks.config(f,'codex')))
    else:
        code=profile/'export';code.mkdir();e['CODEX_HOME']=str(code)
    args=[shutil.which('codex'),'exec','--oss','--local-provider','ollama','-m','qwen2.5:3b','--skip-git-repo-check','--ephemeral','--sandbox','read-only','--json','-']
    t=time.time()
    result=dict(mode=mode,model='qwen2.5:3b',question=q)
    try:
        with tempfile.TemporaryFile() as output,tempfile.TemporaryFile() as err:
            r=sp.run(args,input=((hooks.render(ctx)+'\n' if mode=='export' else '')+q).encode(),env=e,cwd=d,timeout=25,stdout=output,stderr=err)
            output.seek(0);err.seek(0);r.stdout=output.read();r.stderr=err.read()
        events=[]
        for line in r.stdout.splitlines():
            try:event=json.loads(line)
            except:continue
            item=event.get('item',{})
            events.append([event.get('type'),item.get('type'),item.get('text','') if item.get('type')=='agent_message' else '',event.get('usage')])
        result.update(exit=r.returncode,events=events,stderr=[s[:180] for s in r.stderr.decode(errors='replace').splitlines() if 'hook' in s.lower() or 'error' in s.lower()][:4])
    except sp.TimeoutExpired:result.update(timeout=True)
    result['seconds']=round(time.time()-t,3)
    write(proof/(mode+'2.json'),json.dumps(result,ensure_ascii=False,indent=2).replace(os.environ.get('USERNAME','[user]'),'[user]'))
    print(mode,result.get('exit'),len(result.get('events',[])),result['seconds'],flush=True)
finally:proc.terminate();proc.wait(timeout=12)
