"""Project knowledge is a projection of Frontier's append-only ledger."""
import json
import maintenance
import tasks
import craft

KINDS=('Decision','Needs work','Failed','Worked','Lesson')

def read(db,key,task=None):
    rows=[]
    def add(i,when,kind,title,detail,owner,topic=None,attempt='',evidence='',next_step='',source='Project'):
        if task and topic not in (None,task):return
        rows.append(dict(id=i,when=when,kind=kind,title=str(title),text=str(detail),by=owner,
                         task=topic,attempt=attempt,evidence=evidence,next=next_step,source=source))
    titles={}
    for t,events in tasks.history(db,key).items() if db.execute("SELECT 1 FROM sqlite_master WHERE name='task_events'").fetchone() else []:
        titles[t]=events[0]["intent"]
        for e in events:
            def event(kind,body,attempt='',evidence='',nxt='',by='Owner'):
                add(e['id'],e['created'],kind,titles[t],body,by,t,attempt,evidence,nxt,'Task')
            if e['type']=='feedback':
                body=e['words']
                if e.get('keep'):body+='\nKeep '+e['keep']
                if e.get('reject'):body+='\nRevisit '+e['reject']
                event('Accepted' if e.get('accepted') else 'Needs work',body,'Pass #'+str(e['target']),e.get('moment',''),e.get('next',''))
            elif e['type']=='decision':event('Decision',e['verdict']+'\n'+e['reason'])
            elif e['type']=='pass':event('Delivered',e.get('result',''),'Pass #'+str(e['id']),e['build'],by='Builder')
            elif e.get('state')=='failed':
                event('Failed',e.get('lesson','')+'\n'+e.get('why',''),'Finding #'+str(e['id']),e.get('source',''),by='Builder')
            elif e.get('lesson'):event('Lesson',e['lesson'],evidence=e.get('support',''),by='Builder')
    for events in craft.records(db,key).values():
        s=events[0];last=s['id']
        for e in events[1:]:
            if e.get('view')=='Revised gameplay':last=e['id']
            if e['event']=='feedback':
                add(e['id'],e['date'],'Needs work',s['sample'],e['change']+'\nKeep '+e['keep'],'Reviewer',s['task'],'Study #'+str(s['id'])+' capture #'+str(e['right']),e.get('text',''),source='Craft')
            if e['event']=='decision':
                result='Needs work' if e['verdict']=='Revise sample' else 'Accepted' if e['verdict']=='Method approved' else 'Decision'
                add(e['id'],e['date'],result,s['sample'],e['text'],'Owner',s['task'],'Study #'+str(s['id'])+' capture #'+str(last),e['verdict'],source='Craft')
    pins={}
    journal=dict(db.execute('SELECT entry,actor FROM memory_index')) if db.execute("SELECT 1 FROM sqlite_master WHERE name='memory_index'").fetchone() else {}
    for i,kind,raw,date in db.execute('SELECT id,kind,body,created FROM entries WHERE project=? ORDER BY id',(key,)):
        try:r=json.loads(raw)
        except ValueError:r=raw
        if not isinstance(r,dict):
            if kind=='decision':add(i,date,'Decision','Earlier decision',raw,'Recorded')
            continue
        if 'task_event' in r:continue
        if r.get('type')=='repair' and isinstance(r.get('verified'),dict) and type(r['verified'].get('passed'))==bool:
            add(i,date,'Worked' if r['verified']['passed'] else 'Failed','Setup verification',r['spec'].get('reason','Setup change'),'Workbench',attempt='Repair #'+str(i),evidence='Checked '+', '.join(r['verified'].get('checks',{})),source='Setup')
            continue
        x=r.get('studio_memory')
        if i in journal and isinstance(x,dict) and journal[i]==x.get('by') and x.get('kind') in KINDS:
            add(i,date,x['kind'],x['title'],x['text'],x['by'],x['task'],x['attempt'],x['evidence'],x['next'],'Journal')
        elif journal.get(i)=='Owner' and kind=='decision' and 'studio_baseline' in r and (not task or r.get('task') in (None,task)):
            pins[r.get('task')]=r['studio_baseline']
            add(i,date,'Decision','Baseline changed',r['reason'],'Owner',r.get('task'),evidence='Entry #'+str(r['studio_baseline']) if r['studio_baseline'] else 'Cleared')
        elif r.get('frontier')=='Design':
            add(i,date,'Decision',r['title'],r['text'],'Recorded',evidence=r.get('path',''),source='Design')
        elif kind=='decision':
            add(i,date,'Decision',r.get('verdict','Decision'),r.get('reason',raw),'Recorded',evidence='Entry #'+str(i))
        elif r.get('event')=='feedback':add(i,date,'Needs work','Candidate feedback',r.get('intent',''),'Recorded',attempt='Candidate #'+str(r.get('candidate',i)))
        elif r.get('event')=='interrupt':add(i,date,'Interrupted','Stopped pass',r.get('reason',''),'Recorded',attempt='Run #'+str(r.get('begin',i)),next_step=r.get('next',''))
        elif r.get('lesson'):add(i,date,'Lesson',str(r.get('source','Procedure')),r['lesson'],'Recorded')
    rows.sort(key=lambda x:-x['id'])
    for r in rows:r['baseline']=pins.get(r['task'])==r['id']
    groups={}
    for r in rows:
        k=r['kind']
        if k not in ('Needs work','Failed','Worked','Accepted'):continue
        group=groups.setdefault(r['task'],dict(task=r['task'],issues=set(),failures=set(),wins=set(),accepted=set()))
        group[{'Needs work':'issues','Failed':'failures','Worked':'wins','Accepted':'accepted'}[k]].add(r['attempt'] or r['id'])
    return dict(rows=rows,counts=[{k:len(v) if isinstance(v,set) else v for k,v in g.items()} for g in groups.values()],titles=titles)

def run(db,key,a,desktop,action):
    t=a.get('task') or None
    if t and type(t)!=int:raise ValueError('Choose a task number.')
    history=read(db,key,t)
    if t and t not in history['titles']:raise ValueError('Unknown task in this project.')
    if action=='memory':return history
    def field(k,required=False):
        val=a.get(k,'')
        if not isinstance(val,str) or len(val)>12000 or required and not val.strip():raise ValueError('Check '+k+'.')
        return val.strip()
    def append(kind,data,ref):
        db.execute('CREATE TABLE IF NOT EXISTS memory_index(entry integer primary key references entries(id),actor text not null)')
        entry=maintenance.append(db,key,kind,data,ref)
        db.execute('INSERT INTO memory_index VALUES(?,?)',(entry,'Owner' if desktop else 'Builder'))
        return dict(id=entry)
    if action=='baseline':
        if not desktop:raise ValueError('Only the owner can change a baseline in Frontier.')
        i=a.get('entry')
        if i is not None and (type(i)!=int or not any(r['id']==i and r['task']==t and r['kind'] in ('Accepted','Worked') for r in history['rows'])):
            raise ValueError('Choose a successful result for this task.')
        return append('decision',dict(studio_baseline=i,task=t,reason=field('reason',True)),i)
    kind=field('kind',True)
    if kind not in KINDS:raise ValueError('Choose an outcome or decision.')
    result=kind in ('Worked','Failed','Needs work')
    row=dict(kind=kind,title=field('title',True),text=field('text',True),task=t,
             attempt=field('attempt',result),evidence=field('evidence',result),next=field('next'),
             by='Owner' if desktop else 'Builder')
    if any(all(r[k]==v for k,v in row.items()) and r['source']=='Journal' for r in history['rows']):
        raise ValueError('Already recorded. Use a different attempt for a new run.')
    return append('decision' if desktop and kind=='Decision' else 'evidence',dict(studio_memory=row),t)

def brief(db,key,t):
    h=read(db,key,t)
    if not h['rows']:return ''
    lines=['Project memory. Recorded observations are not permission to change scope.']
    for c in h['counts']:
        if c['failures']>=2 or c['issues']>=2:
            lines.append('Multiple unsuccessful attempts. Check the prior evidence and describe what will differ before trying again.')
        lines.append(f"{'Project' if not c['task'] else 'Task #'+str(c['task'])}: {c['issues']} attempts needing revision, {c['failures']} failed, {c['wins']} reported working, {c['accepted']} accepted.")
    top=[x for x in h['rows'] if x['baseline']]
    for kind in ('Decision','Failed','Needs work','Worked','Accepted','Lesson','Interrupted'):
        top.extend([x for x in h['rows'] if x['kind']==kind and not x['baseline']][:2])
    for r in top:
        line=f"#{r['id']} "+('Chosen baseline. ' if r['baseline'] else '')+r['by']+' / '+r['kind']+' / '+r['title']+' / '+r['attempt']+' '+r['text']
        if r['evidence']:line+=' Evidence: '+str(r['evidence'])
        if r['next']:line+=' Next: '+r['next']
        lines.append(line[:950])
    lines.append('Read all entries via frontier_workspace action memory before repeating a failed approach.')
    return '\n'.join(lines)

