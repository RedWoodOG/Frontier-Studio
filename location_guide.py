"""Single documented operation. Never replace an unmanaged document."""
import hashlib,json,os,sqlite3
from pathlib import Path
import studio,maintenance,survey

def run(db,key,g,action,a,desktop):
    scope=json.dumps([key,g['root']])
    root=survey.safe(g['root'])
    path=survey.safe(root/'Studio Locations.md')
    k='location-guide/'+scope
    record=studio.local(db,k,{})
    if path.exists() and (not path.is_file() or path.stat().st_size>500000):
        raise ValueError('The destination is occupied.')
    actual=path.read_bytes() if path.exists() else None
    old=record.get('text')
    prior=old.encode() if old is not None else None
    if prior!=actual:raise ValueError('An existing file or outside edit is protected. Export separately.')
    if action=='location_restore':
        if not record:raise ValueError('No applied guide to restore.')
        text=record.get('backup')
        token=record['restore']
        if a.get('token')!=token:raise ValueError('Reopen the latest restoration point.')
    else:
        scan=studio.local(db,'architecture/'+key,{})
        if scan.get('root')!=g['root'] or not scan.get('plan') or scan['plan']['stale']:raise ValueError('Inspect the project before preparing this guide.')
        paths=list(dict.fromkeys(r['Current path'] for r in scan['plan']['operations'] if r['Operation']=='Move'))
        if not paths:raise ValueError('No related files.')
        for n in paths:
            file=survey.safe(root/n)
            if not file.is_relative_to(root) or not file.is_file() or hashlib.sha256(file.read_text('utf-8-sig').encode()).hexdigest()!=scan['files'][n]['hash']:
                raise ValueError('Source differs. Inspect again before continuing.')
        text='# Related sources\n\n'+scan['plan']['source']+'\n\n'+'\n'.join('- ['+Path(n).name+'](<'+n+'>)' for n in paths)+'\n'
        import difflib
        if old is not None and all(line in old.splitlines() for line in text.splitlines() if line.startswith('- [')):
            text=old
        if 'text' in a:
            edit=a['text']
            if len(edit)>32000 or any(line not in edit.splitlines() for line in text.splitlines() if line.startswith('- [')):raise ValueError('Retain the detected source links.')
            text=edit
        diff=''.join(difflib.unified_diff((old or '').splitlines(True),text.splitlines(True),'Previous','Proposed'))
        token=maintenance.token([scope,scan['stamp'],old,text,record.get('entry')])
        if action=='location_preview':
            return dict(links=paths,diff=diff,path=str(path),before=old,after=text,token=token,changed=text!=old,restore=record.get('restore'),backup=record.get('backup'))
        if old==text or a.get('token')!=token:raise ValueError('Stale or unchanged preview.')
    if not desktop or a.get('confirmed') is not True:raise ValueError('Review and confirm the exact operation in Studio.')
    def write(v):
        if v is None:path.unlink()
        elif not path.exists():
            with path.open('xb') as f:f.write(v)
        else:maintenance.replace(path,v)
    after=text.encode() if text is not None else None
    if (path.read_bytes() if path.exists() else None)!=prior:raise ValueError('Outside edit. Preview again.')
    wrote=False
    try:
        write(after);wrote=True
        if (path.read_bytes() if path.exists() else None)!=after:raise ValueError('Readback failed.')
        entry=maintenance.append(db,key,'evidence',dict(frontier='Work',title=action,path=str(path),backup=old,after=text,verified=True))
        restore=maintenance.token([scope,entry,text,old])
        studio.store(db,k,dict(text=text,backup=old,restore=restore,entry=entry) if text is not None else {})
        db.commit()
        return dict(entry=entry,verified=True,path=str(path),restore=restore)
    except Exception:
        if wrote and (path.read_bytes() if path.exists() else None)==after:write(prior)
        raise

