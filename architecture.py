"""Project architecture model shared by the desktop, CLI and MCP."""
import csv,hashlib,json,os,re,subprocess
from pathlib import Path
import studio,survey,systems,maintenance as m

OPS=['system_proposal','system_library','architecture','architecture_scan','architecture_record','architecture_review']
BASE=Path(__file__).resolve().parent
PARSER=BASE/'architecture-core/target/release'/('studio-architecture.exe' if os.name=='nt' else 'studio-architecture')
SAVE='Persistence and recovery'
METHODS={
'Inventory':'File presence and size only.',
'Text':'A literal match may be a comment or a path constructed at runtime.',
'Syntax':'Tree-sitter declarations and calls. Unreal header annotations are masked for parsing. Names are not resolved types.',
'Dependency':'Relative links, not proof of ownership.',
'Build':'Declared configuration only. No compile or package test.',
'Engine':'No editor or asset registry check in this inspection.',
'Runtime':'No new playthrough. Earlier evidence is labelled separately.',
'Human':'Intent and acceptance remain with the owner.'}

def unreal_syntax(s):
    # Remove reflection annotations only from the parser's input. Preserve source line numbers.
    pattern=r'\b(?:UCLASS|USTRUCT|UENUM|UPROPERTY|UFUNCTION|UMETA|UINTERFACE|GENERATED_BODY|GENERATED_USTRUCT_BODY|DECLARE_DYNAMIC_MULTICAST_DELEGATE\w*)\s*\((?:[^()\n]|\([^()\n]*\))*\)|\b[A-Z0-9_]+_API\b'
    return re.sub(pattern,lambda m:''.join('\n' if c=='\n' else ' ' for c in m[0]),s)

def report(root,active,exclude=()):
    root=survey.safe(root)
    docs=[]; skipped=[]; files={}; links=[]; tests=[]; paths=[]; configs=[]
    def read(p):
        p=survey.safe(p)
        if not p.is_relative_to(root) or p.stat().st_size>4_000_000:
            raise ValueError('Outside root or larger than 4 MB')
        return p.read_text('utf-8-sig',errors='replace')
    def rel(p):return p.relative_to(root).as_posix()
    unreal=active.endswith('.uproject')
    game=survey.safe(root/active).parent if unreal else root
    if not game.is_relative_to(root):raise ValueError('Check project location')
    scan=game/'Source' if unreal else root
    if not scan.is_dir():raise ValueError('Source root unavailable')
    sources={}
    for name in survey.walk(survey.safe(scan),exclude,skipped):
        p=scan/name
        ext=p.suffix.lower()
        if ext not in ('.cpp','.h','.hpp','.c','.cc','.inl','.cs','.js','.jsx','.mjs','.cjs','.gd','.rs','.ts','.py','.java','.swift'):continue
        try:s=read(p)
        except (OSError,ValueError) as e:
            skipped.append([name,str(e)]);continue
        n=rel(p)
        if len(files)>=3500 or sum(v['bytes'] for v in files.values())+len(s)>32_000_000:
            skipped.append([name,'Source limit reached']);break
        files[n]=dict(lines=len(s.splitlines()),bytes=len(s.encode()),hash=hashlib.sha256(s.encode()).hexdigest())
        sources[n]=s
        lang='cpp' if ext in ('.cpp','.h','.hpp','.c','.cc','.inl') else 'javascript' if ext in ('.js','.mjs','.cjs','.jsx') else None
        if lang:docs.append(dict(path=n,text=unreal_syntax(s) if unreal and ext in ('.h','.hpp') else s,language=lang))
        for i,line in enumerate(s.splitlines(),1):
            match=re.match(r'\s*#include\s+"([^"]+)"',line)
            if match:
                target=Path(os.path.abspath(p.parent/match[1]))
                if target.is_relative_to(scan):
                    links.append([n,i,rel(target)])
            if re.search(r'([A-Za-z]:[\\/]|/Users/|/home/)',line):paths.append([n,i,line.strip()[:220]])
            for test in re.findall(r'"(Frontier\.[\w.]+)"',line):tests.append([n,i,test])
            if 'RuntimeDependencies.Add' in line or 'DependencyModuleNames.Add' in line:configs.append([n,i,line.strip()])
    links=[a for a in links if a[2] in files]
    parsed=[]
    if docs:
        proc=subprocess.run([str(PARSER)],input=json.dumps(docs).encode(),capture_output=True,timeout=90,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if proc.returncode:raise ValueError("Source parsing failed. Previous inspection preserved.")
        parsed=json.loads(proc.stdout)["documents"]
    for document in parsed:
        n=document['path']
        for f in document['facts']:
            if f['kind']=='dependency' and f['name'].strip("'\"").startswith('.'):
                target=Path(os.path.abspath((root/n).parent/f['name'].strip("'\"")))
                if target.is_relative_to(root):
                    for tail in ('','.js','/index.js','.mjs'):
                        t=rel(target)+tail
                        if t in files:links.append([n,f['line'],t]);break
    links=[list(x) for x in dict.fromkeys(map(tuple,links))]
    result=dict(schema='architecture.v1',when=studio.now(),root=str(root),active=active,files=files,
                lines=sum(f['lines'] for f in files.values()),links=links,tests=tests,paths=paths,config=configs,
                syntax=parsed,skipped=skipped,findings=[],systems={},assets=[],plan=None,methods=METHODS)
    def finding(area,label,state,title,why,action,refs):
        result['findings'].append(dict(system=area,priority=label,status=state,title=title,why=why,next=action,refs=refs))
    def hits(filename,term):
        return [f'{n}:{i}' for n,s in sources.items() if n.endswith('/'+filename) for i,l in enumerate(s.splitlines(),1) if term in l]
    if unreal:
        settings=game/'Config/DefaultEngine.ini'
        for p in [game/Path(active).name,settings]:
            if p.exists():
                for i,line in enumerate(read(p).splitlines(),1):
                    if any(t in line for t in ('DefaultMap','StartupMap','GameMode','EngineAssociation','"Name"')):configs.append([rel(p),i,line.strip()])
        for n,s in sources.items():
            for i,l in enumerate(s.splitlines(),1):
                for path in re.findall(r'(/Game/[a-zA-Z0-9_/.-]+)',l):
                    base=game/'Content'/path[6:].split('.')[0]
                    if '..' in base.parts:continue
                    found=next((rel(q) for q in [base.with_suffix('.umap'),base.with_suffix('.uasset')] if survey.safe(q).is_file()),None)
                    result['assets'].append([n,i,path,found or 'Check expression or engine'])
    if active=='outputs/SampleLevel/SampleBlockout.uproject':
        for p in sorted(survey.safe(root/'tools/unreal').glob('*.py')):
            for i,l in enumerate(read(p).splitlines(),1):
                if 'UnrealEditor-Cmd' not in l and re.search(r'[A-Za-z]:[\\/]frontier',l,re.I):paths.append([rel(p),i,l.strip()])
        for n,s in sources.items():
            directions=[]
            for i,l in enumerate(s.splitlines(),1):
                names=[]
                if n.endswith('/CombatAnimationComponent.cpp'):
                    if 'const TCHAR* Direction :' in l:directions=re.findall(r'TEXT\("([^"]+)"',l)
                    for prefix,name in re.findall(r'Find(Unarmed)?Clip\(TEXT\("([^"]+)"',l):
                        names.append('Characters/Mannequins/Anims/'+('Unarmed/' if prefix else '')+name)
                    if 'Jog/MF_Unarmed_Jog_%s' in l:names+=['Characters/Mannequins/Anims/Unarmed/Jog/MF_Unarmed_Jog_'+x for x in directions]
                if n.endswith('/SampleLevelStory.cpp') and 'for(auto Name:{TEXT("stone")' in l:
                    names+=['Overlook/Materials/M_FW_'+x for x in re.findall(r'TEXT\("([^"]+)"',l)]
                for name in names:
                    p=survey.safe(game/'Content'/(name+'.uasset'))
                    result['assets'].append([n,i,'/Game/'+name,rel(p) if p.is_file() else 'Check missing file','expanded'])
        clear=hits('ExampleHUD.cpp','if(!USurvivalComponent::ClearCheckpoint')
        fresh=hits('ExampleHUD.cpp','true,TEXT("Fresh")')
        deletion=hits('SurvivalComponent.cpp','Remove(Backup)')
        if clear and fresh and deletion and int(clear[0].rsplit(':',1)[1])<int(fresh[0].rsplit(':',1)[1]):
            finding(SAVE,'Critical reliability','Source sequence','New Journey can erase the old journey',
            'The menu clears the checkpoint before loading the new map. The deletion routine removes both generations. A successful restart cannot show what survives an interruption.',
            'Start with two disposable checkpoints. Interrupt before the replacement write, force a failed save, then cold-load. Require recovery of the previous journey.',clear+fresh+deletion+hits('FrontierPlayerTests.cpp','Frontier.Player.NewJourneyOverOldSave'))
        audit=root/'work/PlayAudit/Audit.html'
        if audit.exists() and 'clears both checkpoints' in read(audit):
            finding(SAVE,'Critical reliability','Historical observation','Earlier test lost both checkpoints','The disposable-profile audit reported lost progress. This observation belongs to that earlier build.','Repeat on an isolated current build before closing the issue.',['work/PlayAudit/Audit.html:6'])
        travel=hits('ExampleHUD.cpp','UGameplayStatics::OpenLevel')+hits('SampleLevelStory.cpp','UGameplayStatics::OpenLevel')+hits('SurvivalComponent.cpp','const bool Travel')
        if len({x.split(':')[0] for x in travel})>=3:
            finding('Travel','Architectural risk','Review ownership','Three systems make travel decisions','The menu picks a resume map, the story starts a transfer, and survival decides whether to accept the save. Adding a destination could leave these rules out of sync.','Trace one transfer and check for conflicting rules before changing responsibilities.',travel)
        switches=hits('ExampleGameMode.cpp','SampleAudit')
        if switches:
            finding('Development tools','Production risk','Shipping unverified','Check the review pawn in Shipping','Development switches select a different pawn and display. Source alone cannot establish the packaged behavior.','Compare normal play and both review switches in a separate Shipping package.',switches+hits('SampleWalk.cpp','IMPLEMENT_PRIMARY_GAME_MODULE'))
        history=survey.safe(root/'work/WorkbenchTrial/CodeReview-20261226')
        if (history/'optional-grouping.csv').is_file() and (history/'historical-references.txt').is_file():
            operations=list(csv.DictReader(read(history/'optional-grouping.csv').splitlines()))
            refs=read(history/'historical-references.txt').splitlines()
            stale=[]
            baseline=history/'source.csv'
            if baseline.is_file():
                for before in csv.DictReader(read(baseline).splitlines()):
                    n=before['path']
                    if n not in files or hashlib.sha256(survey.safe(root/n).read_bytes()).hexdigest()!=before['sha256']:stale.append(n)
            else:stale.append("Missing baseline manifest")
            for op in operations:
                n=op['Current path']
                if n not in files or (op['Operation']=='Include' and not any(a==n and i==int(op['Line']) for a,i,b in links)):stale.append(n)
            result['plan']=dict(operations=operations,refs=refs,stale=stale,source='Earlier review #87 and handoff #88',conflicts=['Choose Gameplay/SampleLevel or Narrative/SampleLevel before relocating files.','Decide whether SampleLevelWalk.inl belongs in Development/Walkthroughs.'])
    if paths:
        finding('Build configuration','Portability','Text matches','Review machine-specific paths',f'{len(paths)} lines contain possible local paths. A second machine may read or write the wrong location.','Resolve paths from the selected project and verify a relocated copy before running an importer.',[f'{n}:{i}' for n,i,_ in paths])
    for f in result['findings']:
        result['systems'].setdefault(f['system'],[]).extend(f['refs'])
    result['factsBySystem']={}
    for system,refs in result['systems'].items():
        relevant=set(refs)
        result['factsBySystem'][system]=[dict(path=d['path'],partial=d['partial'],**x) for d in parsed for x in d['facts'] if d['path']+':'+str(x['line']) in relevant and x['kind']=='call']
    result['stamp']=m.token({k:v for k,v in result.items() if k!='when'})
    return result


def model(db,key,g):
    scan=studio.local(db,"architecture/"+key)
    if scan and scan['root']!=g['root']:scan=None
    events=[]
    for i,body,date in db.execute("SELECT id,body,created FROM entries WHERE project=? AND kind='evidence' ORDER BY id",(key,)):
        try:e=json.loads(body).get("architecture")
        except (ValueError,AttributeError):continue
        if e and e.get("root")==g["root"]:events.append(dict(e,id=i,date=date))
    records={}; approved={}; choices={}; decisions={}
    for e in events:
        if e['op']=='system':
            records[e['system']]=e
            if e.get('approved'):approved[e['system']]=e
        elif scan and e['op']!='inspection' and e.get('stamp')==scan['stamp']:
            if e['op']=='classify':choices[str(e['index'])]=e['choice']
            else:
                decisions[e['op']]=e['choice']
                if e['op']=='structure' and e['choice'].split()[0] in ('Gameplay','Narrative'):
                    decisions.update(destination=e['choice'].split()[0],walk='Together' if 'together' in e['choice'] else 'Development')
    alternatives={}
    if scan and scan.get('plan'):
        for folder in ('Gameplay','Narrative'):
            for walk in ('Together','Development'):
                alternatives[folder+walk]=prepare(scan,dict(decisions=dict(destination=folder,walk=walk),choices=choices),True)
    return dict(game=g['name'],root=g['root'],alternatives=alternatives,milestone=g['milestone'],tasks=g['tasks'],scan=scan,
                records=records,approved=approved,events=events,choices=choices,decisions=decisions,
                setup=g.get('scan'),revision=events[-1]['id'] if events else 0)

def publish(db,key,g,scan):
    if g['root']!=scan['root']:raise ValueError("Folder changed")
    studio.store(db,'architecture/'+key,scan)
    return m.append(db,key,'evidence',dict(frontier='Work',title='Project architecture inspected',
        text=f"{len(scan['files'])} files. {len(scan['findings'])} findings. Static evidence only.",
        architecture=dict(op='inspection',root=g['root'],stamp=scan['stamp'],summary=[x['title'] for x in scan['findings']])))

def run(db,key,g,action,a,desktop):
    if action=='architecture_scan':
        if a.get('confirmed') is not True or a.get('root')!=g['root']:raise ValueError('Confirm the exact production root before inspection.')
        import owner
        inv=m.get(db,key,'inventory')
        active=owner.roles(inv)['Active game']
        result=report(g['root'],active,inv['exclude'])
        if m.get(db,key,'inventory')['root']!=g['root']:raise ValueError("Project changed")
        publish(db,key,g,result)
    if action in ('architecture_record','architecture_review'):db.execute("begin immediate")
    state=model(db,key,g)
    scan=state['scan']
    if action=='system_proposal':
        return systems.procedures.build(a.get('system'),a.get('direction'),systems.TOPICS,scan)
    if action in ('architecture','architecture_scan'):
        if a.get('section')=='reference_review':
            from source_review import classify
            if not scan or not scan.get('plan') or a.get('stamp')!=scan['stamp']:raise ValueError('Reopen the current move proposal.')
            return dict(stamp=scan['stamp'],rows=list(classify(g['root'],scan,state['choices'])))
        if desktop or a.get('detail')=='full':return state
        if a.get('section') in ('syntax','assets','links','files','paths','config','tests','plan','skipped'):
            if not scan:raise ValueError('Inspect first')
            part=scan[a['section']]
            if a['section']=='plan' and part:part=part['refs'] if a.get('historical') else part['operations']
            if isinstance(part,dict):part=list(part.items())
            if a['section']=='syntax':part=[[d['path'],x] for d in part for x in d['facts']]
            rows=[r for r in part or [] if str(a.get('query','')).casefold() in str(r).casefold()]
            start=max(0,int(a.get('offset',0)))
            return dict(total=len(rows),rows=rows[start:start+min(100,max(1,int(a.get('limit',20))))])
        if scan:
            state['scan']={k:scan[k] for k in ('active','stamp','when','systems','factsBySystem','lines','findings','methods')}
            state['scan']['counts']={k:len(scan[k]) for k in ('files','links','tests','assets','paths','syntax')}
        state['events']=state['events'][-8:]
        return state
    if a.get('revision')!=state['revision']:raise ValueError('History changed. Reopen architecture before saving.')
    if action=='architecture_record':
        system=a.get('system')
        if system not in systems.TOPICS:raise ValueError('Choose a system')
        fields=a.get('fields',{})
        if not isinstance(fields,dict) or not fields or any(k not in systems.FIELDS or not isinstance(v,str) or len(v)>5000 for k,v in fields.items()) or not any(v.strip() for v in fields.values()):raise ValueError('Describe the system in the supplied fields.')
        answers=a.get('answers',{})
        if not isinstance(answers,dict) or any(k not in systems.SAVE or not isinstance(v,list) or any(item not in systems.SAVE[k] for item in v) for k,v in answers.items()):raise ValueError('Check your save choices.')
        if a.get('approve') and not desktop:raise ValueError('Owner approval is available in Studio.')
        if a.get('approve') and not all(fields.get(f,'').strip() for f in ('owner','requirements','failure','verification')):raise ValueError('Include an owner, requirements, recovery and verification before approving.')
        direction=a.get('direction',{})
        if not isinstance(direction,dict) or any(not isinstance(v,str) or len(v)>1200 for v in direction.values()):raise ValueError('Check the direction.')
        approved=a.get('approve') is True
        if approved and 'Decide later' in direction.values():raise ValueError('Resolve the open choice before adopting this plan.')
        e=dict(op='system',direction=direction,system=system,fields=fields,answers=answers,approved=approved,stamp=scan and scan['stamp'])
        title=system+(' requirements approved' if approved else ' proposal')
        text='\n'.join([systems.FIELDS[k]+': '+v for k,v in fields.items() if v.strip()]+[k+': '+', '.join(v) for k,v in answers.items() if v])
        area='Design' if approved else 'Work'
    else:
        if not scan or not scan['plan'] or scan['stamp']!=a.get('stamp'):raise ValueError("Check the latest change proposal")
        op=a.get('op');choice=a.get('choice')
        allowed={'classify':['Historical','Active automation','Generated','Unknown','Investigate'],'rehearsal':['Apply to isolated source copy'],'structure':['Keep','Defer','Prepare isolated plan','Gameplay together','Narrative together','Gameplay with separate walkthrough','Narrative with separate walkthrough'],'destination':['Gameplay','Narrative'],'walk':['Together','Development']}
        if op not in allowed or choice not in allowed[op]:raise ValueError('Unknown review action')
        if not desktop and op!='classify':raise ValueError("The owner decides in Studio.")
        e=dict(op=op,choice=choice,stamp=scan['stamp'])
        if op=='classify':
            if 'indexes' in a:
                ids=a['indexes']
                if not isinstance(ids,list) or not ids or any(type(i)!=int or not 0<=i<len(scan['plan']['refs']) for i in ids) or not a.get('support','').strip():raise ValueError('Choose references and give supporting evidence.')
                for index in sorted(set(ids)):
                    record=dict(e,index=index,reference=scan['plan']['refs'][index],support=a['support'],root=g['root'],by='Owner' if desktop else 'Builder')
                    entry=m.append(db,key,'evidence',dict(frontier='Work',title='Reference review',text=choice+' '+record['reference'],architecture=record))
                return dict(entry=entry)
            i=a.get('index')
            if type(i)!=int or not 0<=i<len(scan['plan']['refs']):raise ValueError('Select a reference')
            e.update(index=i,reference=scan['plan']['refs'][i])
        if op=='rehearsal':
            import rehearsal
            previous=state['events'][-1]
            if a.get('confirmed') is not True or not previous.get('plan') or previous.get('stamp')!=scan['stamp'] or previous['plan']!=prepare(scan,state):
                raise ValueError('Prepare and review the current isolated plan first.')
            e['result']=rehearsal.run(scan,previous['plan'],BASE)
        if choice=='Prepare isolated plan':
            if not all(state['decisions'].get(x) for x in ('destination','walk')) or scan['plan']['stale'] or any(state['choices'].get(str(i)) not in ('Historical','Active automation','Generated') for i in range(len(scan['plan']['refs']))):
                raise ValueError('Resolve the two locations and classify all references against current source first.')
            if state['decisions'].get('structure') in ('Keep','Defer'):
                raise ValueError('Choose a new layout before preparing a change.')
            e['plan']=prepare(scan,state)
        title='Sample Level grouping'
        text=op+' — '+choice+' '+e.get('reference','')
        area='Work'
    e.update(root=g['root'],by='Owner' if desktop else 'Builder')
    return dict(entry=m.append(db,key,'evidence',dict(frontier=area,title=title,text=text,architecture=e)),record=e)

def prepare(scan,state,preview=False):
    for path,info in ([] if preview else scan['files'].items()):
        current=survey.safe(Path(scan['root'])/path)
        if not current.is_file() or hashlib.sha256(current.read_text('utf-8-sig').encode()).hexdigest()!=info['hash']:
            raise ValueError("Source has changed. Inspect again before planning.")
    plan=scan['plan']
    paths={}
    for r in plan['operations']:
        if r['Operation']!='Move':continue
        folder=state['decisions']['destination']+'/SampleLevel'
        if r['Current path'].endswith('SampleLevelWalk.inl') and state['decisions']['walk']=='Development':folder='Development/Walkthroughs'
        old=r['Current path']
        new=r['Proposed path'].replace('Gameplay/SampleLevel/',folder+'/')
        if not preview and survey.safe(Path(scan['root'])/new).exists():raise ValueError('Destination occupied: '+new)
        paths[old]=new
    edits=[]
    for src,line,dst in scan['links']:
        if src not in paths and dst not in paths:continue
        after=os.path.relpath(paths.get(dst,dst),Path(paths.get(src,src)).parent).replace('\\','/')
        if after!=os.path.relpath(dst,Path(src).parent).replace('\\','/'):edits.append([src,line,after])
    return dict(moves=paths,includes=edits,automation=[s for i,s in enumerate(plan['refs']) if state['choices'].get(str(i))=='Active automation'],
                recovery="Back up the source and affected scripts, verify a restore to a different root, then edit only a disposable copy.",
                verify="Rebuild editor and game, run registered tests with disposable saves, package both routes and verify recovery. No live change authorized.")

