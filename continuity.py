"""Frontier continuity. Reads must never bootstrap a missing ledger."""
import hashlib,json,os,re,sqlite3,time
from contextlib import closing
from pathlib import Path
import studio,experience,systems,tasks

OPS=['continuity_'+x for x in 'bind brief context lookup record health diagnose decide grant repair probe'.split()]
CLIENTS=('claude','codex','antigravity')
def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def connect(file,write=False):
    p=Path(file).resolve(strict=True)
    if not p.is_file(): raise ValueError('Missing ledger')
    db=sqlite3.connect(p.as_uri()+'?mode='+('rw' if write else 'ro'),uri=True,timeout=.25)
    if not write: db.execute('pragma query_only=on')
    db.execute('pragma trusted_schema=off')
    return db

def registration(db,k):
    p=studio.local(db,'profile',{})
    row=db.execute("select data,body from projects join wb03 on id=project where id=? and name='inventory'",(k,)).fetchone()
    if not row or not p.get('when') or not studio.local(db,'connection'): raise ValueError('Confirm game in Setup')
    game,inv=map(json.loads,row)
    root=Path(inv['root']).resolve(strict=True)
    if not root.is_dir() or root==Path(root.anchor) or not root.is_absolute() or str(root)!=p.get('games',{}).get(k) or str(root)!=inv['root']:
        raise ValueError('Unconfirmed or changed root')
    return root,game

def identity(path):
    s=Path(path).stat()
    return [str(Path(path).resolve()),str(s.st_dev),str(s.st_ino)]
def grants(db):
    return studio.local(db,'continuity/v1',{})
def bind(db,file,k,a,desktop=False):
    root,game=registration(db,k)
    c=a.get('client')
    if not desktop:
        if c not in CLIENTS or not a.get('session') or not a.get('root'): raise ValueError('Client, session and root required')
        candidates=[]
        cwd=Path(a['root']).resolve(strict=True)
        if not cwd.is_dir(): raise ValueError('Missing workspace')
        for name,raw in db.execute("select project,body from wb03 where name='inventory'"):
            other=Path(json.loads(raw)['root']).resolve()
            if cwd.is_relative_to(other): candidates.append(name)
        if candidates != [k]: raise ValueError('Ambiguous or unrelated workspace')
        grant=grants(db).get(k,{}).get(c,{})
        if grant.get('identity')!=[identity(file),identity(root)] or not grant.get('read'): raise ValueError('No current grant')
    else: grant={'read':True,'record':True}
    return root,game,grant

def source(root,rel):
    if not rel:return None
    p=Path(rel)
    if p.name.casefold() in {'credentials','credentials.json','secrets.json','id_rsa','id_ed25519'} or p.suffix.casefold() in {'.pem','.key','.pfx','.sqlite3','.db'}:raise ValueError('Private source')
    if p.is_absolute() or p.drive or ':' in rel or any(x.lower() in {'..','saved','intermediate','deriveddatacache','build','archive','private','binaries','node_modules','migration'} or x.startswith('.') for x in p.parts):
        raise ValueError('Use a relative editable source')
    q=root/p
    if q.resolve()!=q or not q.resolve().is_relative_to(root):raise ValueError('Source redirected')
    return q
def fingerprint(root,rel):
    try:
        p=source(root,rel)
        if p and p.is_file() and p.stat().st_size<16*1024*1024:
            return hashlib.sha256(p.read_bytes()).hexdigest()
    except (OSError,ValueError):pass
    return None

# Phrases are subject/translation cues, never project decisions.
GUIDE={
'map':('map maps cartography atlas parchment cartographic coastline navigation','Navigation','Printed style or navigation behavior?'),
'hair':('hair haircut helmet strands hairstyle fringe portrait gloss silhouette','Character customization','Is it the outer silhouette or the surface reflections when she turns?'),
'sound':('hear heard hearing wall walls sound footsteps voice voices listening audio','Environmental interaction','Should the player know the direction or just notice a sound?'),
'save':('save saved saves saving autosave autosaves checkpoint checkpoints persistence','Persistence and recovery','Which progress should survive a reload?')}
def words(s):return set(re.findall(r'[\w-]{3,}',s.casefold()))-set('the this what and were let how for with that about our from would could can are should have'.split())
def topics(s):return {k for k,(terms,*_) in GUIDE.items() if words(s)&words(terms)}
def revision(db,k):return db.execute('select coalesce(max(id),0) from entries where project=?',(k,)).fetchone()[0]
def metadata(db,k):
    if not db.execute("select 1 from sqlite_master where name='continuity_events'").fetchone():return {}
    return {i:json.loads(b) for i,b in db.execute('select entry,meta from continuity_events where project=?',(k,))}
def record(db,k,root,a,owner,grant):
    if not grant.get('record'):raise ValueError('Recording not enabled')
    eid=a.get('event','')
    if not re.fullmatch(r'[\w.-]{6,128}',eid):raise ValueError('Stable event ID required')
    db.execute('create table if not exists continuity_events(project text,event text,entry integer unique,meta text,primary key(project,event))')
    stamp=digest([owner,{x:y for x,y in a.items() if x not in ('session','root','previous')}])
    old=db.execute('select entry,meta from continuity_events where project=? and event=?',(k,eid)).fetchone()
    if old:
        if json.loads(old[1])['stamp']!=stamp:raise ValueError('Event already used')
        return dict(id=old[0],duplicate=True)
    if a.get('previous')!=revision(db,k):raise ValueError('Revision changed. Refresh before recording.')
    kind='Decision' if owner else a.get('kind','Lesson')
    if kind not in ('Lesson','Failed','Worked','Needs work') and not owner:raise ValueError('Only observations and proposed changes')
    scope=a.get('scope','global').strip().casefold()
    subject=a.get('subject','').strip().casefold()
    if not subject or not scope or max(len(scope),len(subject))>90:raise ValueError('Subject and scope required')
    rel=a.get('source','')
    source(root,rel)
    m=dict(stamp=stamp,scope=scope,subject=subject,source=rel,hash=fingerprint(root,rel),
           withdrawn=owner and a.get('withdraw') is True,critical=owner and a.get('critical') is True,
           reason=a.get('reason',''),rejected=a.get('rejected',''),client='Studio' if owner else a['client'])
    if owner and not m['reason'].strip():raise ValueError('Include the reason')
    row=dict(a,kind=kind,title=a.get('title') or subject)
    if owner:row['text']+='\nReason: '+m['reason']+('\nRejected: '+m['rejected'] if m['rejected'] else '')
    receipt=experience.run(db,k,row,owner,'remember')
    db.execute('insert into continuity_events values(?,?,?,?)',(k,eid,receipt['id'],json.dumps(m)))
    return dict(receipt,revision=receipt['id'],actor=m['client'],implementation_permission=False)

def projection(db,k,root):
    meta=metadata(db,k)
    rows=experience.read(db,k)['rows']
    for r in rows:
        m=meta.get(r['id'],{})
        r.update(m)
        r.pop('stamp',None)
        r.setdefault('scope','global')
        r.setdefault('subject',r['title'].casefold())
        if r['kind']=='Decision' and r['by']!='Owner':r['kind']='Unconfirmed note'
        if r['kind']=='Decision' and r.get('source')=='Task':r['kind']='Task verdict'
        if r['kind']=='Decision' and r.get('source')=='Craft':r['kind']='Study verdict'
    import architecture
    game=json.loads(db.execute('select data from projects where id=?',(k,)).fetchone()[0])
    model=architecture.model(db,k,dict(root=str(root),milestone=game['milestone'],name=game['title'],tasks=[]))
    for topic,event in model['approved'].items():
        rows=[r for r in rows if r['id']!=event['id']]
        rows.append(dict(id=event['id'],kind='Decision',by='Owner',subject=topic,scope='global',text=event['fields'].get('requirements',''),evidence='Approved architecture'))
    for (body,) in db.execute("select body from studio where account=? and name like 'production/%'",(studio.account(),)):
        history=json.loads(body)
        if not history:continue
        h=history[-1]
        if h['scope'][:2]!=[k,str(root)]:continue
        ret=(h.get('draft',{}).get('returns') or [{}])[-1]
        rows.append(dict(id=h.get('entry',0),kind='Handoff '+h['event'],by='Studio',subject=h['scope'][2],scope='global',
                         text=h['brief'],next=ret.get('next',''),evidence=ret.get('path','')))
    return sorted(rows,key=lambda x:-x['id'])

def select(db,k,root,game,a,op):
    rev=revision(db,k)
    rows=projection(db,k,root)
    prompt=a.get('message','')[:16000]
    keys=words(prompt)
    cues=topics(prompt)
    if not cues and (keys&{'that','same','continue','again','earlier','one','thing'} or re.search(r'\b(it|that|her|this)\b',prompt,re.I)):
        cues=topics(a.get('active',''))
    resume=bool(re.search(r'pick up|left off|resume|continue|last time|where were',prompt,re.I))
    heads={};candidates=[];skipped={};changed=[]
    for r in rows:
        slot=(r['subject'],r['scope'],r.get('task'))
        title=r['subject']+' '+r.get('title','')
        if r['kind']=='Decision':
            if slot in heads and ('withdrawn' in r or r.get('source')=='Journal'):
                skipped[r['id']]='superseded by '+str(heads[slot]);continue
            if 'withdrawn' in r:heads[slot]=r['id']
        related=bool(cues & topics(title)) or bool(words(title)&keys)
        score=10*related+len(keys&words(title+' '+r['text']))+3*bool(cues&topics(r['text']))
        if score or r.get('critical') or r.get('baseline') or (not prompt and r['kind']=='Decision') or (resume and (r.get('next') or r.get('source'))):
            candidates.append((r,score))
        else:skipped[r['id']]='outside subject'
    if op=='lookup':
        for r in rows:
            if r['id']==a.get('id'):
                return dict(project=k,revision=rev,record=decorate(r,root),state=skipped.get(r['id'],'current'),implementation_permission=False)
        raise ValueError('Unknown project record')
    matches=any(score for _,score in candidates)
    if not cues and matches:
        cues=topics(max(candidates,key=lambda p:p[1])[0]['subject'])
    if prompt and not (matches or cues or resume or re.search(r'\b(game|project|design|work|idea|scene|character|build|play|level)\b',prompt,re.I)):
        return dict(skipped=True,revision=rev)
    focus=next((r for r in rows if r.get('next') and r['id'] not in heads.values() and r.get('kind')!='Decision'),None) or next((r for r in rows if r.get('next') and not str(skipped.get(r['id'],'')).startswith('superseded')),{})
    editable=next((r['source'] for r in rows if 'hash' in r and r.get('source') and not r.get('withdrawn') and not str(skipped.get(r['id'],'')).startswith('superseded')),'')
    work=next((r for r in rows if r['kind']=='Worked'),{})
    task={}
    if db.execute("select 1 from sqlite_master where name='task_events'").fetchone():
        histories=tasks.history(db,k)
        if histories:
            tid,events=max(histories.items(),key=lambda p:p[1][-1]['id'])
            task=dict(id=tid,intent=events[0]['intent'][:240],state=tasks.state(events))
    data=dict(project=k,revision=rev,subject=', '.join(sorted(cues)),objective=game['milestone'][:240],task=task,
        next=focus.get('next','')[:240],editable=editable,
        latest_result=compact(work,root) if work else None,implementation_permission=False,records=[],truncated=False)
    if cues:
        name=sorted(cues)[0];_,method,question=GUIDE[name]
        if name in ('hair','sound'):data.update(possible_question=question)
        if name=='hair':
            import craft
            data['method']='Compare '+craft.AREAS['shape']+' Then check surface response under the same light.'
        if name=='save':data['method']=systems.TOPICS[method]['steps'][0]
        if name=='map' and re.search(r'legib|navigation|clarity',prompt,re.I):data['method']='Compare the map with what the player should be able to discover at this point.'
    if not cues and keys:
        import craft
        match=max(craft.LESSONS,key=lambda x:len(words(x['title'])&keys))
        if len(words(match['title'])&keys)>=2:
            data['method']='Craft #'+str(match['id'])+' '+match['title']+' · '+match['check'][:220]
    data['missing_evidence']=not bool(work) or 'stale' in str(data['latest_result'])
    def priority(pair):
        r,n=pair
        return (bool(r.get('critical') or r.get('baseline')),r['kind']=='Decision',n,r['kind']=='Failed',r['id'])
    for r,score in sorted(candidates,key=priority,reverse=True):
        item=compact(r,root)
        if len(json.dumps([data,item],ensure_ascii=False).encode())>3650:
            data['truncated']=True;skipped[r['id']]='payload limit';continue
        data['records'].append(item)
        if r['id']>int(a.get('since',0)):changed.append(r['id'])
    data['changed']=changed
    if any(r.get('partial') for r in data['records']):data['truncated']=True
    if op=='diagnose':data.update(excluded=skipped,included='critical, baseline, active subject or term overlap. Local exceptions override global rules.')
    return data

def decorate(r,root):
    v=dict(r)
    if r.get('hash') and fingerprint(root,r['source'])!=r['hash']:v['validity']='stale source, retest required'
    elif r['kind']=='Worked':v['validity']='reported result only' if not r.get('hash') else 'reported result, source unchanged'
    return v
def compact(r,root):
    v=decorate(r,root)
    fields=('id','by','kind','subject','scope','text','next','evidence','validity','client','attempt')
    d={x:str(v[x])[:550] if isinstance(v[x],str) else v[x] for x in fields if v.get(x)}
    if 'hash' in r and r['source']:d['source']=r['source']
    if r.get('critical'):d['durable']=True
    if r.get('withdrawn'):return dict(id=r['id'],subject=r['subject'],scope=r['scope'],kind='WITHDRAWN',text='Earlier advice no longer applies')
    if any(isinstance(v.get(x),str) and len(v[x])>550 for x in fields):d['partial']=True
    return d

def run(file,action,k,a,desktop=False):
    op=action.removeprefix('continuity_')
    if action not in OPS:raise ValueError('Unknown action')
    if op in ('decide','grant','repair','probe') and not desktop:raise ValueError('Studio only')
    write=op in ('record','decide','grant')
    with closing(connect(file,write)) as db,db:
        db.execute('begin immediate' if write else 'begin')
        root,game,grant=bind(db,file,k,a,desktop)
        if op=='grant':
            if a.get('confirmed') is not True or a['client'] not in CLIENTS:raise ValueError('Confirmation required')
            gs=grants(db);gs.setdefault(k,{})[a['client']]=dict(identity=[identity(file),identity(root)],read=a.get('read') is True,record=a.get('record') is True)
            studio.store(db,'continuity/v1',gs)
            return {'saved':True}
        if op in ('record','decide'):return record(db,k,root,a,op=='decide',grant)
        if op=='bind':return dict(project=k,root=str(root),session=a.get('session'),revision=revision(db,k),permissions=grant)
        if op in ('health','repair','probe'):
            import coordinator
            if op=='repair':return coordinator.manage(file,'repair')
            if op=='probe':return coordinator.probe()
            return dict(coordinator.health(file,k),root=str(root),revision=revision(db,k),grants=grants(db).get(k,{}))
        result=select(db,k,root,game,a,op)
        if not desktop and op!='diagnose':
            import coordinator
            coordinator.current(file,k,result['revision'])
        return result
