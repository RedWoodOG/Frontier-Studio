"""Per-client installer. Explicit options only. Leaves unrelated settings intact."""
import os,sys,argparse,shutil,time,json,subprocess,uuid
from pathlib import Path
from continuity_hook import config
from coordinator import home
from continuity import CLIENTS,digest

def atomic(path,body):
    path.parent.mkdir(parents=True,exist_ok=True)
    t=path.with_name('.'+path.name+'.'+uuid.uuid4().hex)
    with t.open('xb') as f:f.write(body);f.flush();os.fsync(f.fileno())
    t.replace(path)
def encode(d):return (json.dumps(d,ensure_ascii=False,indent=2)+'\n').encode()
def merge(file,c,path,remove=False):
    path=path.resolve()
    key=home(file)/(c+'-'+digest(str(path))[:16]+'.json')
    original=path.read_bytes() if path.exists() else None
    def unique(pairs):
        if len(dict(pairs))!=len(pairs):raise ValueError('Duplicate settings keys. Resolve manually.')
        return dict(pairs)
    obj=json.loads(original.decode('utf-8-sig'),object_pairs_hook=unique) if original is not None else {}
    state=json.loads(key.read_bytes()) if key.exists() else None
    if remove and not state:return 'No managed change'
    patch=state['patch'] if state else config(file,c)
    group=next(iter(patch))
    if not isinstance(obj,dict) or not isinstance(obj.get(group,{}),dict):raise ValueError('Unexpected hook configuration')
    if remove and original is None: key.unlink();return 'Already absent'
    if not remove and state and patch!=config(file,c):raise ValueError('Uninstall previous version first')
    prior=list(obj.get(group,{}))
    existed=group in obj
    for event,items in patch[group].items():
        arr=obj.setdefault(group,{}).setdefault(event,[])
        if not isinstance(arr,list):raise ValueError('Invalid event list')
        if remove:
            if arr.count(items[0])!=1:raise ValueError('Managed hook changed. Inspect it before removal.')
            arr.remove(items[0])
            if not arr and event not in state['prior']:obj[group].pop(event)
        elif items[0] not in arr:
            if 'continuity_hook.py' in json.dumps(arr):raise ValueError('Conflicting Frontier installation')
            arr.extend(items)
        elif not state:raise ValueError('Existing hook is unmanaged')
    if remove and not obj[group] and not state['existed']:obj.pop(group)
    if not remove and state and original==encode(obj):return 'Already installed'
    if original is not None:
        backup=path.with_name(path.name+'.frontier-'+str(time.time_ns())+'.bak')
        with backup.open('xb') as b:b.write(original)
    if (path.read_bytes() if path.exists() else None)!=original:raise ValueError('Concurrent configuration change')
    if not state:atomic(key,encode(dict(prior=prior,existed=existed,missing=original is None,patch=patch)))
    if remove and not obj and state['missing']:path.unlink()
    else:atomic(path,encode(obj))
    if remove:key.unlink()
    return 'Removed' if remove else 'Installed. Review client trust before use.'
def startup(file,folder,remove=False):
    exe=Path(sys.executable).with_name('pythonw.exe')
    script=Path(__file__).with_name('coordinator.py').resolve()
    p=folder/('Frontier-'+home(file).name+'.cmd')
    command='@echo off\r\n'+subprocess.list2cmdline([str(exe),str(script),'start','--db',str(file)])+'\r\n'
    if any(x in command for x in '%&|<>^!'):raise ValueError('Unsupported startup path')
    body=command.encode('mbcs')
    if p.exists() and p.read_bytes()!=body:raise ValueError('Existing startup entry differs')
    if remove:p.unlink(missing_ok=True)
    else:atomic(p,body)
    return str(p)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['preview','install','remove','enable-startup','disable-startup'])
    p.add_argument('client',choices=CLIENTS,nargs='?')
    p.add_argument('--db',type=Path,default=Path(__file__).resolve().with_name('workbench.sqlite3'))
    p.add_argument('--settings',type=Path)
    a=p.parse_args();file=a.db.resolve()
    if 'startup' in a.action:
        print(startup(file,Path(os.environ['APPDATA'])/'Microsoft/Windows/Start Menu/Programs/Startup',a.action=='disable-startup'))
    elif not a.client:p.error('Specify a client')
    else:
        dest=a.settings or {'claude':Path(os.environ.get('CLAUDE_CONFIG_DIR',Path.home()/'.claude'))/'settings.json','codex':Path(os.environ.get('CODEX_HOME',Path.home()/'.codex'))/'hooks.json','antigravity':Path.home()/'.gemini/config/hooks.json'}[a.client]
        print(dest)
        print(encode(config(file,a.client)).decode() if a.action=='preview' else merge(file,a.client,dest,a.action=='remove'))
