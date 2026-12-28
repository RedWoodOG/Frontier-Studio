"""Craft studies are append-only ledger events. Still images travel with SQLite backups."""
from pathlib import Path
import hashlib, json, io, math
from PIL import Image, ImageOps
import survey, tasks, maintenance

BASE=Path(__file__).resolve().parent
SOURCES=json.loads((BASE/'craft_sources.json').read_text('utf8'))
FIELDS='discipline title area outcome ask term mistake steps check tools source diagram'.split()
LESSONS=[]
for i,line in enumerate((BASE/'craft.txt').read_text('utf8').splitlines(),1):
    row=dict(zip(FIELDS,line.split('|'),strict=True))
    LESSONS.append(dict(row,id=i,url=SOURCES[row['source']]))
VIEWS=['Reference','Current gameplay','Neutral gray','Wireframe','Silhouette','Side angle','Material','Revised gameplay','Performance','Combined gameplay']
ISSUES=['It looks artificial','It looks too clean','It looks flat','It doesn’t match my reference','The shapes repeat','The mechanism looks wrong','It feels disconnected','It changes between the editor and game','It breaks down at a distance','Something feels wrong. I don’t know what.']
AREAS=dict(shape='Does the outline read at playing distance?',proportions='Are the parts sized correctly against a known object?',construction='How would someone assemble it?',attachment='What holds the parts together?',weight='What supports it?',thickness='Which surfaces need a visible edge?',surface='How should each material respond to light?',wear='What caused the marks here?',function='What should move or change?',integration='Does this belong in the game and its surroundings?')
WHEEL=['Mechanism • What does the axle drive?','Contact • Where does the hand grip and release?','Motion • What opens, rotates or translates?','Route • Trace the water from the release to its receiver.','Materials • Which dry surfaces change first?','Sound • Locate resistance, movement and arrival.','Camera • Can normal player movement reveal the receiver?','Gameplay • What becomes possible before confirmation?','Persistence • What survives a return on a disposable profile?','Story • Who benefits from the repair?']
OPS=['craft_library','craft_list','craft_open','craft_start','craft_capture','craft_feedback','craft_decide']
def library():
    return dict(lessons=LESSONS,views=VIEWS,issues=ISSUES,areas=AREAS,wheel=WHEEL,
      usage={'craft_start':'sample, direction, standard, source (original path or version record), lesson (number), optional task, issue, area, requirements, measurements, preserve, wheel (boolean). Creates a task if omitted.',
      'craft_list':'optional task','craft_open':'study number',
      'craft_capture':'study, latest, view, version, setup (camera, lighting and pose), path to local still. Performance uses text instead of path.',
      'craft_feedback':'study, latest, left and right capture IDs, keep, change, optional rect [x,y,width,height] normalized to the right image, optional lesson learned in text',
      'craft_decide':'Owner window only. Approval of a sample never edits related assets.'})

def records(db,key):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='craft_events'").fetchone():return {}
    out={}
    for study,i,body,date in db.execute('SELECT c.study,e.id,e.body,e.created FROM craft_events c JOIN entries e ON e.id=c.entry WHERE e.project=? ORDER BY e.id',(key,)):
        out.setdefault(study,[]).append(dict(json.loads(body)['craft'],id=i,date=date))
    return out

def summary(events):
    s=events[0]
    verdict='Single sample'
    for r in events:
        if r['event']=='feedback':verdict='Revision requested'
        if r['event']=='capture' and r['view']=='Revised gameplay':verdict='Review sample'
        if r['event']=='decision':verdict=r['verdict']
    return dict(study=s['id'],task=s['task'],lesson=s['procedure']['id'],sample=s['sample'],latest=events[-1]['id'],state=verdict)

def brief(events):
    s=events[0]; lesson=s['procedure']; h=summary(events)
    lines=[f"Craft #{s['id']} · {s['sample']} · {h['state']}",'Original task — '+s['original'],'Direction — '+s['direction'],'Art standard — '+s['standard'],'Original source — '+s['source'],'Investigate — '+s['issue']+' / '+s['area'],'Keep — '+s['preserve'],'Requirements — '+s['requirements'],'Measurements and limits — '+s['measurements'],lesson['ask'],lesson['steps'],lesson['check'],lesson['tools']+' · '+lesson['url'],*s['questions']]
    for r in events[1:]:
        if r['event']=='capture':
            lines.append(f"#{r['id']} {r['view']} · {r['version']} · {r['setup']} · {r.get('path',r.get('text'))} "+r.get('sha256',''))
        elif r['event']=='feedback':
            lines.append(f"Compare #{r['left']} → #{r['right']}, region on right (x,y,w,h) {r['rect'] or 'whole'} — Keep {r['keep']} / Change {r['change']} / {r['text']}")
        else:lines.append(f"Owner · {r['verdict']} · {r['text']}")
    lines.append('Keep the original editable. Match framing and exposure. Inspect geometry, collision and costs in the native tools. Record uncertainties.')
    lines.append('Plan related work only within the recorded scope. Check the combined result in play.' if h['state']=='Method approved' else 'One sample only. Do not propagate this change.')
    return '\n'.join(lines)

def task_context(db,key,t):
    return '\n\n'.join(brief(rows) for rows in records(db,key).values() if rows[0]['task']==t)

def still(path):
    p=Path(path)
    if not p.is_absolute() or str(p).startswith('\\\\') or p.suffix.lower() not in ['.png','.jpg','.jpeg','.webp']:
        raise ValueError('Use an absolute local PNG, JPEG or WebP path.')
    p=survey.safe(p)
    if not p.is_file() or p.stat().st_size>32*1024**2:raise ValueError('Choose a still up to 32 MB.')
    raw=p.read_bytes()
    return image_meta(raw,p)

def image_meta(raw,p):
    with Image.open(io.BytesIO(raw),formats=['PNG','JPEG','WEBP']) as im:
        if im.width*im.height>26000000 or getattr(im,'is_animated',False):raise ValueError('Choose a single frame up to 26 megapixels.')
        mime=Image.MIME[im.format]
        im.load()
        im=ImageOps.exif_transpose(im)
        meta=dict(path=str(p),sha256=hashlib.sha256(raw).hexdigest(),width=im.width,height=im.height,mime=mime)
    return meta,raw

def run(db,key,action,a,owner=False):
    allrows=records(db,key)
    def text(k,required=True):
        v=a.get(k,'')
        if not isinstance(v,str) or len(v)>12000 or (required and not v.strip()):raise ValueError('Check '+k+'.')
        return v
    if action=='craft_list':
        return [summary(v) for v in reversed(allrows.values()) if not a.get('task') or v[0]['task']==a['task']]
    image=None
    if action=='craft_start':
        lesson=a.get('lesson')
        if type(lesson)!=int or not 1<=lesson<=len(LESSONS):raise ValueError('Select a procedure.')
        procedure=LESSONS[lesson-1]
        data={k:text(k) for k in ['direction','standard','sample','source']}
        data.update({k:text(k,False) for k in ['requirements','measurements','preserve','issue','area']})
        data['area']=data['area'] or procedure['area']
        if data['area'] not in AREAS:raise ValueError('Unknown area')
        t=a.get('task')
        db.execute('CREATE TABLE IF NOT EXISTS task_events(task integer,entry integer primary key references entries(id))')
        if not t:t=tasks.record(db,key,None,'evidence','start',dict(intent=data['direction'],refs=[]))
        rows=tasks.history(db,key,t).get(t) if type(t)==int else None
        if not rows:raise ValueError('Unknown project task.')
        data.update(task=t,event='start',original=rows[0]['intent'],procedure=procedure,questions=WHEEL if a.get('wheel') is True else [])
        study=None
    else:
        study=a.get('study')
        events=allrows.get(study) if type(study)==int else None
        if not events:raise ValueError('Unknown project study.')
        if action=='craft_open':return dict(summary(events),events=events,brief=brief(events))
        if a.get('latest')!=events[-1]['id']:raise ValueError('The study changed. Reopen it first.')
        captures={r['id']:r for r in events if r['event']=='capture'}
        state=summary(events)['state']
        if action=='craft_capture':
            view=text('view')
            if view not in VIEWS:raise ValueError('Choose a capture type.')
            if view=='Combined gameplay' and state!='Method approved':raise ValueError('Review the sample before expanding.')
            data=dict(event='capture',view=view,version=text('version'),setup=text('setup'))
            if view=='Performance':data['text']=text('text')
            else:
                if owner and "frame" in a:
                    import base64
                    image=base64.b64decode(a['frame'],validate=True)
                    meta,image=image_meta(image,a["sourceLabel"])
                else:meta,image=still(text('path'))
                data.update(meta)
        elif action=='craft_feedback':
            pair=[a.get(x) for x in ('left','right')]
            if any(type(i)!=int or i not in captures or 'sha256' not in captures[i] for i in pair) or pair[0]==pair[1]:raise ValueError('Select two different image records.')
            rect=a.get('rect')
            if rect is not None:
                if not isinstance(rect,list) or len(rect)!=4 or not all(type(n) in (int,float) and math.isfinite(n) and 0<=n<=1 for n in rect) or min(rect[2:])<=0 or rect[0]+rect[2]>1.000001 or rect[1]+rect[3]>1.000001:raise ValueError('Invalid image region.')
            data=dict(event='feedback',left=pair[0],right=pair[1],rect=rect,keep=text('keep'),change=text('change'),text=text('text',False))
        elif action=='craft_decide':
            if not owner:raise ValueError('Only the owner window can record a method decision.')
            verdict=text('verdict')
            if verdict not in ['Method approved','Revise sample','Combined result reviewed']:raise ValueError('Choose a decision.')
            if verdict=='Method approved':
                views={x['view']:i for i,x in captures.items()}
                if not all(v in views for v in VIEWS[:2]+['Revised gameplay']):raise ValueError('Attach the reference, current and revised gameplay before approval.')
                last=max((r['id'] for r in events if r['event']=='feedback' or r.get('verdict')=='Revise sample'),default=0)
                if not views['Revised gameplay']>last:raise ValueError('Attach the revised pass after your feedback.')
            if verdict=='Combined result reviewed':
                approval=max((r['id'] for r in events if r.get('verdict')=='Method approved'),default=0)
                if state!='Method approved' or not any(r['view']=='Combined gameplay' and i>approval for i,r in captures.items()):raise ValueError('Attach combined gameplay after approval.')
            data=dict(event='decision',verdict=verdict,text=text('text'))
        else:raise ValueError('Unknown craft action')
    db.execute('CREATE TABLE IF NOT EXISTS craft_events(entry integer primary key references entries(id),study integer,still blob)')
    i=maintenance.append(db,key,'evidence',dict(craft=data),study or data.get('task'))
    db.execute('INSERT INTO craft_events VALUES (?,?,?)',(i,study or i,image))
    return dict(study=study or i,latest=i,task=(allrows[study][0]['task'] if study else data['task']))

