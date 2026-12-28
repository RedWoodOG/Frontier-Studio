"""Reviewed same-volume archival. No game source rewrites or engine asset moves."""
import os, re, json, hashlib, base64, uuid, urllib.parse, time
from pathlib import Path
import maintenance as ledger, survey, studio

OPS=['archive_'+n for n in 'scan plan submit history approve cancel apply verify restore audit'.split()]
TYPES={'Builds','Studies','Workspaces','Deliveries','Logs'}
MARKERS={'.uproject','.godot','.unityproject'}
PARK=MARKERS|{'.lnk','.cmd','.bat'}
CODE={'.cmd','.bat','.ps1','.sh','.py','.cpp','.inl','.h','.cs','.ini','.js','.ts','.toml','.xml','.json','.html','.yaml','.yml'}
SKIP={'archive','migration','.git','.codex','.claude','.svn'}
def require(test,message):
    if not test:raise ValueError(message)

def rel(value):
    require(isinstance(value,str) and value,'Provide a project-relative path.')
    parts=value.replace('\\','/').split('/')
    require(all(x and x not in ('.','..') and x==x.strip() and not x.endswith('.') and not re.search(r'[:*?"<>|\x00-\x1f]',x) and not os.path.isreserved(x) for x in parts),'Invalid project path: '+value)
    return Path(*parts)

def path(root,name):
    p=survey.safe(root/rel(name))
    require(p.is_relative_to(root),'Outside project')
    return p

def walk(root,scope=False):
    if root.is_file():
        yield root
        return
    def error(e):raise e
    for d,dirs,files in os.walk(root,onerror=error):
        base=Path(d)
        dirs.sort();files.sort()
        if scope:
            dirs[:]=[n for n in dirs if n.lower() not in SKIP|{'node_modules','deriveddatacache','intermediate','saved','.venv','__pycache__'}]
        file_set=set(files)
        for n in dirs+files:
            p=base/n
            if survey.link(p):
                if scope:
                    if n in dirs:dirs.remove(n)
                    continue
                raise ValueError('Linked path in move: '+str(p))
            if n in file_set:yield p
            elif not scope:yield p

def digest(v):return hashlib.sha256(v).hexdigest()
def identity(p):
    st=p.stat()
    return [st.st_ino,st.st_size,st.st_mtime_ns,survey.digest(p)] if p.is_file() else [st.st_ino]
def active_game(db,key,root):
    import owner
    inv=ledger.get(db,key,'inventory')
    active=owner.roles(inv).get('Active game')
    require(active and path(root,active).is_file(),'Confirm the active game in Setup first.')
    return rel(active)

def scan(root,active):
    choices={}
    for p in walk(root,True):
        n=p.relative_to(root)
        if n.is_relative_to(active.parent) or n.parts[0].lower() in ('assets','tools','tasks'):continue
        if p.suffix.lower() in MARKERS or p.name in ('project.godot','loop.project.json'):
            source=n.parent;category='Workspaces'
        elif p.suffix.lower()=='.exe' and p.parent.name.lower()=='windows':
            source=n.parent;category='Builds'
        elif p.suffix.lower()=='.zip':source=n;category='Deliveries'
        elif p.suffix.lower()=='.log' and 'backup' in p.name.lower():source=n;category='Logs'
        else:continue
        if len(source.parts)<2 or active.is_relative_to(source):continue
        choices[source.as_posix()]=dict(source=source.as_posix(),category=category,reason='Review '+p.name+' and the entire containing selection. Age and name do not establish that it is obsolete.')
    return dict(active=active.as_posix(),candidates=list(choices.values()))

def references(root,paths,active):
    # Longest first so a parent cannot swallow a more specific consumer.
    aliases={p.as_posix().lower():p for p in paths}
    rx=re.compile(r'(?<![\w.-])(?:'+'|'.join(re.escape(x) for x in sorted(aliases,key=len,reverse=True))+r')(?=/|[^\w.-]|$)',re.I)
    refs=[];edits=[];blocked=[]
    for f in walk(root,True):
        n=f.relative_to(root)
        if any(n.is_relative_to(s) for s in paths):continue
        ext=f.suffix.lower()
        if ext not in CODE|{'.md','.lnk'}:continue
        if f.stat().st_size>8000000:
            blocked.append('Oversized consumer requires inspection: '+n.as_posix());continue
        b=f.read_bytes()
        if ext=='.lnk':
            contents=b.decode('latin1')+'\n'+b.decode('utf-16le','ignore')+'\n'+b[1:].decode('utf-16le','ignore')
        else:contents=b.decode('utf8','replace')
        def change(m):
            raw=urllib.parse.unquote(m[1])
            if ':' in raw or raw.startswith(('/','\\')):return m[0]
            target=Path(os.path.normpath(n.parent/raw))
            for s,dest in paths.items():
                if target.is_relative_to(s) and (root/target).exists():
                    after=dest/target.relative_to(s)
                    if target.suffix.lower() in PARK:after=Path(str(after)+'.archived')
                    url=urllib.parse.quote(os.path.relpath(after,n.parent).replace('\\','/'),safe='/.-_')
                    refs.append(dict(file=n.as_posix(),line=contents.count('\n',0,m.start())+1,kind='Markdown link',before=m[1],after=url))
                    return ']('+url+')'
            return m[0]
        if ext=='.md':
            revised=re.sub(r'\]\(([^)\n]+)\)',change,contents)
            if revised!=contents:
                if f.stat().st_nlink>1 or n.name.lower()=='agents.md' or any(part.lower() in {'history','evidence','recovery'} for part in n.parts):
                    blocked.append('Protected document: '+n.as_posix());continue
                require(contents.encode()==b,'Check document encoding: '+str(n))
                edits.append(dict(file=n.as_posix(),before=base64.b64encode(b).decode(),after=base64.b64encode(revised.encode()).decode()))
            continue
        for line,raw in enumerate(contents.splitlines(),1):
            v=raw.replace('\\\\','/').replace('\\','/').replace('%~dp0','').replace('$PSScriptRoot/','').replace('$(ProjectDir)/','')
            parent=n.parent.as_posix()+'/'
            qualified=raw.replace(chr(92),'/').replace('%~dp0',parent).replace('$PSScriptRoot/',parent).replace('$(ProjectDir)/',active.parent.as_posix()+'/')
            hit=rx.search(v) or rx.search(qualified)
            if not hit:
                for s in paths:
                    if s.is_relative_to(n.parent) and re.search(r'(?<![\w.-])'+re.escape(s.relative_to(n.parent).as_posix())+r'(?=[/\\]|[^\w.-]|$)',v,re.I):
                        hit=s;break
            if hit:
                item=f'{n.as_posix()}:{line}'
                blocked.append(item)
                refs.append(dict(file=n.as_posix(),line=line,kind='Consumer needs inspection',text=raw[:200]))
                if ext=='.lnk':break
    return refs,edits,blocked

def plan(root,active,items,db,key):
    require(os.name=='nt','The archive executor requires Windows non-overwriting rename semantics.')
    require(isinstance(items,list) and 0<len(items)<=250,'Select 1 to 250 items.')
    paths={};moves=[];park=[];guard=[];inventory={};size=0
    for item in items:
        require(isinstance(item,dict) and set(item)=={'source','category'},'Use source and category only.')
        s=rel(item['source']);cat=item['category']
        require(cat in TYPES and len(s.parts)>=2 and not any(x.lower() in SKIP|{'assets','tools','tasks','.game-dev','savegames'} for x in s.parts),'Protected project area: '+str(s))
        require(not active.is_relative_to(s) and not s.is_relative_to(active.parent),'Active game protected.')
        require(not any(s.is_relative_to(x) or x.is_relative_to(s) for x in paths),'Overlapping selection.')
        f=path(root,s.as_posix());d=Path('Archive')/cat/s
        require(f.exists() and not path(root,d.as_posix()).exists(),'Missing source or occupied destination: '+str(s))
        require(f.is_dir() or f.suffix.lower() in PARK|{'.zip','.log'},'Loose source and engine assets require a separate procedure.')
        require(not any(x.lower() in ('saved','profiles','recovery','evidence','source','content','config','migration','originals','sourceart') for x in s.parts),'Protected project content')
        require(f.stat().st_dev==root.stat().st_dev,'Cross-volume operation')
        paths[s]=d
        moves.append([s.as_posix(),d.as_posix()])
        for p in ([f] if f.is_dir() else [])+list(walk(f)):
            n=p.relative_to(root)
            if p.suffix.lower() in ('.sav','.blend','.psd','.kra','.sqlite3','.db') or any(x.lower() in ('savegames','.git','profiles','sourceart') for x in n.parts):raise ValueError('Protected state: '+n.as_posix())
            if p.suffix.lower() in ('.uasset','.umap'):guard.append('Use native asset tools: '+n.as_posix())
            if p.is_file() and p.stat().st_nlink>1:guard.append('Check shared file: '+n.as_posix())
            inventory[n.as_posix()]=identity(p)
            if p.is_file():
                size+=p.stat().st_size
                if p.suffix.lower() in PARK:
                    q=(d/p.relative_to(f)).as_posix()
                    require(not path(root,n.as_posix()+'.archived').exists(),'Parked filename collision')
                    park.append([q,q+'.archived'])
    refs,edits,block=references(root,paths,active)
    for entry,body in db.execute("select id,body from entries where project=?",(key,)):

        text=body.replace('\\\\','/').replace('\\','/').lower()
        for source in paths:
            if source.as_posix().lower() in text:
                block.append(f'Check retained evidence in ledger entry {entry}')
                break
    return dict(root=str(root),active=active.as_posix(),activeHash=survey.digest(root/active),items=items,moves=moves,park=park,inventory=inventory,bytes=size,references=refs,edits=edits,blocked=guard+block,
        limits='Literal paths and local Markdown links only. Check dynamic loads, external tools, builds and editor dependencies before approving. Restore before replaying historical scripts.')


def audit(root):
    recovery=path(root,'Archive/Recovery/plan.json')
    if not recovery.is_file():return dict(message='No historical plan found.')
    data=json.loads(recovery.read_text('utf-8-sig'))
    moves=data['ops'];park=data['park'];issues=[];checked=0
    for a,b in [*moves.items(),*park.items()]:
        require(rel(b).parts[0].lower()=='archive','Unexpected historical destination')
        if path(root,a).exists() or not path(root,park.get(b,b)).exists():issues.append(a)
    for source,expected in data['inventory'].items():
        parent=Path(source)
        while parent.as_posix() not in moves and parent.parts:parent=parent.parent
        if not parent.parts:issues.append(source);continue
        dest=(Path(moves[parent.as_posix()])/Path(source).relative_to(parent)).as_posix()
        try:
            st=path(root,park.get(dest,dest)).stat()
            if [st.st_ino,st.st_size,st.st_mtime_ns]!=expected:issues.append(source)
            else:checked+=1
        except FileNotFoundError:issues.append(source)
    loose=path(root,'Archive/Recovery/loose.json')
    extra=json.loads(loose.read_text('utf-8-sig')) if loose.exists() else []
    for a,b,h in extra:
        require(rel(b).parts[0].lower()=='archive' and rel(b).suffix.lower() in {'.log','.zip'},'Unexpected supplemental file')
        f=path(root,b)
        if path(root,a).exists() or not f.is_file() or survey.digest(f)!=h:issues.append(a)
    return dict(message='Historical external operation. Use the original recovery procedure.',moves=len(moves),parked=len(park),matchingMetadata=checked,supplemental=len(extra),issues=issues)

def fingerprint(p):
    return digest(json.dumps(p,sort_keys=True,separators=(',',':')).encode())

def public(p):
    return {k:v for k,v in p.items() if k not in ('inventory','edits')}|dict(digest=fingerprint(p),files=len(p['inventory']),backup=[e['file'] for e in p['edits']],rollback=[pair[::-1] for pair in reversed(p['moves']+p['park'])])

def check(root,p,applied):
    require(survey.digest(path(root,p['active']))==p['activeHash'],'Active game changed')
    parks=dict(p['park']);actual={}
    for source,dest in p['moves']:
        a,b=(parks.get(dest,dest),source) if applied else (source,dest)
        top=path(root,a)
        require(top.exists() and not path(root,b).exists(),'Missing or occupied path: '+a)
        if applied and a!=dest:require(not path(root,dest).exists(),'Occupied intermediate path')
        for f in ([top] if top.is_dir() else [])+list(walk(top)):
            actual[f.relative_to(root).as_posix()]=identity(f)
    expected={}
    for n,val in p['inventory'].items():
        if applied:
            for src,dst in p['moves']:
                if n==src or n.startswith(src+'/'):
                    n=dst+n[len(src):];n=parks.get(n,n);break
        expected[n]=val
    require(actual==expected,'Files changed since review. Inspect both locations.')
    for e in p['edits']:
        require(path(root,e['file']).read_bytes()==base64.b64decode(e['after' if applied else 'before']),'Document drift: '+e['file'])

def write_doc(root,e,reverse):
    f=path(root,e['file'])
    require(f.read_bytes()==base64.b64decode(e['after' if reverse else 'before']),'Document changed')
    tmp=f.with_name('.studio-'+uuid.uuid4().hex)
    with tmp.open('xb') as out:
        out.write(base64.b64decode(e['before' if reverse else 'after']))
        out.flush();os.fsync(out.fileno())
    tmp.replace(f)

def execute(root,p,reverse,log):
    done=[];created=[]
    def step(op):
        kind,a,b=op
        if kind=='doc':write_doc(root,a,b);return ('doc',a,not b)
        src,dst=path(root,a),path(root,b)
        require(src.exists() and not dst.exists(),'Move conflict: '+b)
        for parent in reversed(dst.parents):
            if parent.is_relative_to(root) and not parent.exists():
                parent.mkdir();created.append(parent)
        src.rename(dst)
        return ('move',b,a)
    moves=[('move',a,b) for a,b in p['moves']+p['park']]
    if reverse:moves=[('move',b,a) for _,a,b in reversed(moves)]
    try:
        for op in moves+[('doc',e,reverse) for e in p['edits']]:
            done.append(step(op))
            log(op[1] if op[0]=='move' else op[1]['file'])
        check(root,p,not reverse)
        return [x.relative_to(root).as_posix() for x in created]
    except Exception:
        for undo in reversed(done):step(undo)
        for d in reversed(created):
            if not any(d.iterdir()):d.rmdir()
        check(root,p,reverse)
        raise

def run(db,key,g,action,a,desktop):
    root=survey.safe(g['root'])
    active=active_game(db,key,root)
    if action=='archive_audit':return audit(root)
    if action=='archive_scan':return scan(root,active)
    db.execute('begin immediate')
    slot='archives/'+key
    history=studio.local(db,slot,[])
    def show(row):
        return public(row['plan'])|{k:v for k,v in row.items() if k not in ('plan','journal')}
    if action not in ('archive_history','archive_verify'):
        require(not any(x['status'] in ('Applying','Restoring','Inspect recovery') for x in history),'Resolve previous recovery first')
    if action=='archive_history':return [show(x) for x in history[::-1]]
    def record(status):
        r.update(status=status,when=studio.now())
        body=dict(kind='log',mode='headless',scene='Archive workflow',build='Studio 21',title='Archive '+status,archive=r['id'],digest=r['digest'],summary=status,when=r['when'])
        r['entry']=ledger.append(db,key,'evidence',body)
        if status in ('Applied','Restored','Inspect recovery') or 'failed' in status:
            ledger.append(db,key,'handoff',dict(finding='layout',evidence=r['entry'],next='Review archive '+r['id']+' in Improvements. Verify the files and check external consumers. Recovery: '+r['recovery']),r['entry'])
        studio.store(db,slot,history)
        return show(r)
    if action in ('archive_plan','archive_submit'):
        p=plan(root,active,a['items'],db,key)
        if action=='archive_plan':return public(p)
        require(a.get('digest')==fingerprint(p) and not p['blocked'],'Plan changed or blocked')
        r=dict(id=uuid.uuid4().hex,plan=p,digest=fingerprint(p),journal=[])
        history.append(r)
        return record('Awaiting approval')
    r=next((x for x in history if x['id']==a.get('id')),None)
    require(r and r['digest']==a.get('digest')==fingerprint(r['plan']),'Select the exact reviewed revision')
    p=r['plan']
    require(str(root)==p['root'] and p['active']==active.as_posix(),'Project changed')
    status=r['status']
    if action=='archive_verify':
        require(status in ('Applied','Restored'),'No completed transaction')
        check(root,p,status=='Applied')
        return show(r)|dict(verified=True)
    if action!='archive_apply':
        require(desktop and a.get('confirmed') is True and a.get('root')==str(root),'Owner confirmation in Studio required')
    if action=='archive_cancel':
        require(status in ('Awaiting approval','Approved'),'Cannot cancel')
        return record('Cancelled')
    reverse=action=='archive_restore'
    if reverse:
        require(status in ('Applied','Restore failed and rolled back'),'Only applied operations can be restored')
        check(root,p,True)
    else:
        require(status==('Awaiting approval' if action=='archive_approve' else 'Approved'),'Approval required or already consumed')
        require(not p['blocked'] and fingerprint(plan(root,active,p['items'],db,key))==r['digest'],'Inputs changed. Review a new plan.')
        if action=='archive_approve':return record('Approved')
    folder=path(root,'Archive/Recovery/Studio-'+r['id'])
    if not reverse:
        folder.mkdir(parents=True,exist_ok=False)
        (folder/'plan.json').write_text(json.dumps(p),encoding='utf8')
        r['recovery']=str(folder)
    require(fingerprint(json.loads(path(root,(folder/'plan.json').relative_to(root).as_posix()).read_text('utf8')))==r['digest'],'Recovery record changed')
    record('Restoring' if reverse else 'Applying');db.commit()
    db.execute('begin immediate')
    history=studio.local(db,slot,[])
    r=next(row for row in history if row['id']==r['id'])
    try:
        with (folder/('restore-'+uuid.uuid4().hex+'.jsonl' if reverse else 'apply.jsonl')).open('x') as journal:
            def log(name):
                journal.write(json.dumps(name)+'\n');journal.flush();os.fsync(journal.fileno())
            made=execute(root,p,reverse,log)
        if not reverse:r['made']=made
        else:
            for d in reversed(r.get('made',[])):
                f=path(root,d)
                if f.is_dir() and not any(f.iterdir()):f.rmdir()
    except Exception as e:
        r['error']=str(e)
        try:check(root,p,reverse)
        except Exception:return record('Inspect recovery')
        return record('Apply failed and rolled back' if not reverse else 'Restore failed and rolled back')
    return record('Restored' if reverse else 'Applied')

