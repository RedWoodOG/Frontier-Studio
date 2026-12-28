"""Apply only audited payload files with preimage validation and a local rollback point."""
import argparse,hashlib,json,os,uuid,shutil,sys
from pathlib import Path
from contextlib import closing
import sqlite3
PUBLIC={'owner.py','owner.html','frontier.py','continuity.js','continuity.css','coordinator.py','continuity_setup.py','continuity_fixture.py','continuity.py','continuity_hook.py','continuity_mcp.py','test_continuity.py','Continuity.md'}
def hashfile(p):
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None
def apply(p,data):
    if data is None:
        p.unlink(missing_ok=True);return
    t=p.with_name('.'+p.name+'.'+uuid.uuid4().hex)
    with t.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    t.replace(p)
def run(folder,action):
    root=folder.resolve(strict=True)
    bundle=Path(__file__).resolve().parent
    if not (root/'workbench.py').is_file() or root==bundle:raise ValueError('Choose the installed Studio directory')
    table=json.loads((bundle/'manifest.json').read_bytes())
    if set(table)!=PUBLIC:raise ValueError('Unexpected payload')
    backup=root/'.continuity-rollback'/hashfile(bundle/'manifest.json')[:16]
    if backup.resolve()!=backup:raise ValueError('Redirected backup')
    revert=action=='rollback'
    pending=[]
    for name,meta in table.items():
        target=root/name
        if target.resolve()!=target or target.is_symlink():raise ValueError('Redirected file '+name)
        payload=bundle/'payload'/name
        if hashfile(payload)!=meta['after']:raise ValueError('Payload mismatch '+name)
        before,after=meta['before'],meta['after']
        src=payload
        if revert:
            src=backup/name
            before,after=after,before
        current=hashfile(target)
        if current==after:continue
        if current!=before:raise ValueError('Local changes preserved. Review '+name)
        if src.resolve()!=src or hashfile(src)!=after:raise ValueError('Missing rollback source '+name)
        pending.append((target,src,after,before))
    print('Files to update',len(pending),'Recovery',backup)
    if action=='check' or not pending:return
    backup.mkdir(exist_ok=True,parents=True)
    if not revert:
        for target,src,after,before in pending:
            if before:
                old=backup/target.name
                if old.exists() and hashfile(old)!=before:raise ValueError('Conflicting recovery file')
                if not old.exists():shutil.copyfile(target,old)
                if hashfile(old)!=before:raise ValueError('Backup verification failed')
    saved=[]
    try:
        for target,src,after,before in pending:
            if hashfile(target)!=before:raise ValueError('Target changed')
            saved.append((target,target.read_bytes() if before else None,after))
            apply(target,src.read_bytes() if after else None)
            if hashfile(target)!=after:raise ValueError('Write verification failed')
    except Exception:
        for target,body,after in reversed(saved):
            if hashfile(target)==after:apply(target,body)
        raise
    print('Verified',action)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['check','install','rollback'])
    p.add_argument('--target',type=Path,required=True)
    a=p.parse_args()
    run(a.target,a.action)
