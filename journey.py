"""Production actions derived from the shared project snapshot and pending decisions."""
import hashlib, re
from pathlib import Path
import survey

SIDE='6241a132a82fc2a84eba6d00057eccaa54c97be48a1ec1be008c0e9ec0ed9db9'
GLOBAL={'methods','discovery','returnRule','policy'}
GUARDS='Preserve register eligibility, optional exploration, departure save protection, windlass return and the sealed royal line. No other destination changes.'
LOAD='Six historical UE 5.9 Development runs on one PC measured 2.818–3.633 s for LoadMap at the arch. Two GPUs, 1080p, offscreen without audio. This is not a current presented latency measurement. Trace the load and first controllable frame separately. See work/PlayAudit/speed.md lines 3–7 and 23–34.'
def questions(q,local,prior):
    common=[
        q('methods','Which kinds of travel should the game allow?','Choose any combination. Individual crossings stay as they are until separately reviewed.','World design',
          ('door','Marked entrances','Easy to find, but each needs an approach.','Map the permitted entrances.','Try an eligible and a locked entrance.'),
          ('map','Map destinations','Faster navigation can bypass discoveries.','List destinations that may appear on the map.','Check a locked destination stays inaccessible.'),
          ('walk','Connected paths','A crossing may still need a loading pause.','Mark streaming or loading boundaries separately.','Approach each boundary at walking speed.')),
        q('discovery','When can players choose a destination?','Discovery and permission to enter can be different.','Story',
          ('visit','After visiting it','Keeps the first trip meaningful.','Record discovery only after arrival.','Compare the map before and after arrival.'),
          ('story','When the story opens it','Travel can become available before a visit.','Track story permission separately.','Test the gate on both sides of the milestone.')),
        q('returnRule','How should players get back?','Check both directions before adding a new link.','World design',
          ('same','Return by the same route','Simple to learn but requires backtracking.','Pair each entrance with a return point.','Return and verify the original side.'),
          ('other','Use a separate exit','An alternate exit needs clear directions.','Identify the return landmark.','Try returning without a map marker.'))]
    if not local:return common+prior
    entry,departure,arrival,resume=prior
    entry=q('entry','Should Alex be able to turn back before going underground?','Reading the logbook grants permission to enter. It does not have to move the player.','Story',
        ('keep','Keep the button at the arch','Reading the logbook leaves her free to explore.','Keep the current entry. No entry rewrite. Review what happens if saving fails.','Read the logbook, walk away, return and press the interaction button.'),
        ('walk','Cross when she walks through the arch','She can turn back before the threshold. Loading is a separate decision.','Detect one inward crossing after eligibility. Latch until the player leaves the arrival trigger so the landing cannot immediately send her back.','Stop short, cross once, remain at the landing and return at the lift.'),
        ('read','Go underground immediately after reading','This conflicts with the earlier walk-back direction.','Hold implementation until the owner resolves the loss of exploration.','Compare the old walk back with an isolated example.'))
    load=q('loading','How should this crossing load?','The trigger and the loading policy are independent. '+LOAD,'World loading',
        ('pause','Allow a short loading pause','The wait needs a visible response.','Trace input to loading and control recovery. Keep the trigger unchanged.','Record the first frame accepting movement after arrival.'),
        ('prepare','Prepare the landing ahead of time','Earlier preparation can increase memory use.','Profile a staged load and a late-load fallback on a disposable copy.','Compare peak memory and travel latency on the same route.'),
        ('continuous','Investigate uninterrupted control','Requires profiling and collision readiness before making a promise.','Trace the current map load, initialization, first stable frame and first accepted input.','Compare the same route in presented and offscreen runs.'))
    success=q('success','After a successful arrival save, where should Continue resume?','A verified arrival checkpoint exists. The earlier departure is a fallback only if retained.','Menu and persistence',
        ('landing','At the saved landing','Restores the completed crossing.','Load the verified destination record.','Close after arrival and verify the landing on Continue.'),
        ('origin','At the earlier departure','This repeats the journey and needs a retained source record.','Check both generations before offering the earlier record.','Verify the return does not duplicate rewards.'))
    resume.update(title='If arrival was never saved, where should Continue resume?',help='The departure checkpoint is the last established record. Choosing retry at the landing does not make arrival durable.')
    resume['choices'][0].update(result='At the saved departure',tradeoff='The player repeats the crossing.',action='Recover the valid departure when the new checkpoint is missing.')
    resume['choices'][1].update(tradeoff='Only possible with a separately persisted transfer record. A retry alone is insufficient.')
    return [entry,departure,load,arrival,success,resume]+common

def matched(root,scan,suffix):
    for n,v in scan.get('files',{}).items():
        if n.endswith('/'+suffix):
            f=survey.safe(Path(root)/n)
            if f.is_file() and hashlib.sha256(f.read_text('utf-8-sig').encode()).hexdigest()==v['hash']:return n
    return ''

def project_data(g,scan,topic,refs):
    root=Path(g['root'])
    data={}
    if topic=='Equipment':
        owner=matched(root,scan,'ExampleCharacter.cpp')
        if owner and '/Game/Props/Gear_Compass/SK_Gear_Compass' in (root/owner).read_text('utf-8-sig'):
            files=['assets/Props/Gear_Compass/'+x for x in ('Gear_Compass_work.blend','SK_Gear_Compass.blend','SK_Gear_Compass.fbx')]
            files+=['outputs/SampleLevel/Content/Props/Gear_Compass/SK_Gear_Compass.uasset']
            present=[x for x in files if survey.safe(root/x).is_file()]
            refs.extend(present)
            data['assets']=[dict(path=x,role={'.blend':'Possible master','.fbx':'Transfer file','.uasset':'Runtime import'}[Path(x).suffix]) for x in present]
            for name in ('fit_gear.py','build_gear.py','import_gear.py'):
                script=Path(files[0]).parent/name
                if survey.safe(root/script).is_file():
                    data['assets'].append(dict(path=script.as_posix(),role='Procedure to inspect'))
                    refs.append(script.as_posix())
            refs.append(owner)
            data['assets'].append(dict(path=owner,role='Character consumer'))
            data['wearable']=str(sum(x.endswith('.blend') for x in present))+' Blender candidates located. Confirm the exporting master and sleeve fit in Blender before reimporting. File presence does not establish export lineage.'
    if topic=='Travel':
        for suffix,token in [('SampleLevelStory.cpp','if(AtArch()){Travel(true)'),('SampleDepths.inl','bool USampleLevelStory::AtArch'),('SampleLevelStory.cpp','DepartureFailed = !'),('SampleLevelStory.cpp','void USampleLevelStory::CheckpointArrival')]:
            n=matched(root,scan,suffix)
            if n:
                num=next((i for i,line in enumerate((root/n).read_text('utf-8-sig').splitlines(),1) if token in line),None)
                if num:refs.append(f'{n}:{num}')
        for suffix,token in [('SampleLevelStory.cpp','UGameplayStatics::OpenLevel(this,West'),('ExampleHUD.cpp','OpenLevel(this,Record->SavedMapName'),('SurvivalComponent.cpp','const bool Travel = bTransfer')]:
            n=matched(root,scan,suffix)
            if n:
                for number,line in enumerate((root/n).read_text('utf-8-sig').splitlines(),1):
                    if token in line:refs.append(f'{n}:{number}')
        path=survey.safe(root/'work/PlayAudit/speed.md')
        if path.is_file() and path.stat().st_size<100000:
            rows=re.findall(r'bench[01][abc]/play\.log\) \| [\d.]+ \| ([\d.]+)',path.read_text('utf-8-sig'))
            if len(rows)==6 and min(rows)=='2.818' and max(rows)=='3.633':data['load']=LOAD
    if topic in ['Build configuration','Platform packaging']:
        rule=matched(root,scan,'SampleBlockout.Build.cs')
        consumer=matched(root,scan,'SampleWalk.cpp')
        if rule and consumer:
            lines=(root/consumer).read_text('utf-8-sig').splitlines()
            rows=[]
            for i,line in enumerate((root/rule).read_text('utf-8-sig').splitlines(),1):
                m=re.search(r'RuntimeDependencies.Add\("\$\(ProjectDir\)/([^"]+)"',line)
                if not m:continue
                name=m[1];src=survey.safe(root/Path(scan['active']).parent/name)
                if not src.is_relative_to(root):continue
                uses=[f'{consumer}:{j}' for j,x in enumerate(lines,1) if name in x]
                rows.append(dict(input=str(src.relative_to(root)),declaration=f'{rule}:{i}',sourceHash=hashlib.sha256(src.read_bytes()).hexdigest() if src.is_file() else None,
                    stage='Check project directory/'+name,archive='Check extracted project directory/'+name,consumer=uses,runtime='Exercise the corresponding map on a disposable profile. Unverified.'))
            data['packaging']=rows
    return data

def validate_pin(c,d,verify=False):
    pin=d.get('pin')
    if not pin:return
    if not c['task']:raise ValueError('Pin requires a review task.')
    row=next((v for v in c['media'] if v['sha256']==pin.get('sha256') and v['entry']==pin.get('entry') and v['path']==pin.get('path')),None)
    if not row:raise ValueError('Stale recording identity. Select the matching take and pin again.')
    if pin['sha256']==SIDE and abs(pin['duration']-11)>.016:raise ValueError('Unexpected recording duration.')
    if not 0<=pin['seconds']<=pin.get('end',pin['seconds'])<=pin['duration']:raise ValueError('Choose a range within this recording.')
    if verify:
        with survey.safe(row['path']).open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=pin['sha256']:raise ValueError('The recording changed. Pin the current version.')

def actions(c,d,items):
    route=c['scope'][2];data=c['projectData'];starter=c['starter']
    answers={v['question']:v for v in items}
    refs=c['refs'];out=[]
    for i in items:
        key=i['question'];eff=i['effect'];globalRule=route=='Travel' and key in GLOBAL
        scope='Game-wide' if globalRule else 'Sample Level entrance' if route=='Travel' and c['roles'] else 'This example'
        action=eff['action'] if eff else 'Keep open. Inspect current behavior without changing it.'
        check=eff['check'] if eff else 'Record the missing decision.'
        tools='Existing project tools';src=refs[:4];consumer='Isolated test of '+route;guard='Preserve approved requirements and the original source.'
        if route=='Travel' and c['roles']:
            tools='C++ editor and Unreal Editor on an isolated copy'
            guard=GUARDS
            if globalRule:
                tools='Studio design record';src=[];consumer='Future route plans only. No existing crossing will be rewritten.'
            else:
                match={'entry':['SampleLevelStory.cpp:399','SampleDepths.inl:23'],'departure':['SampleLevelStory.cpp:331','SurvivalComponent.cpp'],'arrival':['SampleLevelStory.cpp:377','SurvivalComponent.cpp'],'loading':['SampleLevelStory.cpp:338'],'resume':['ExampleHUD.cpp','SurvivalComponent.cpp'],'success':['ExampleHUD.cpp','SurvivalComponent.cpp']}
                src=[r for r in refs if any(n in r for n in match.get(key,[]))] or refs
                consumer='Marked arch to windlass landing. Return through SampleDepths.inl:136.'
                if key=='entry' and i['choice']=='keep':tools='Studio and the existing route record';consumer='Next decision on departure failure. Keep existing gameplay.'
                if key=='entry' and i['choice']=='read':guard+=' Immediate travel is blocked by the walk-back conflict.'
                if key=='entry' and i['choice'] in ('walk','custom') and d.get('scopeTarget')!='local':action='Confirm the affected entrance before work. Proposed only. '+action
        elif c['task']:
            tools='Recording player';consumer='Owner review of task '+str(c['task']);src=[d['pin']['path']] if d.get('pin') else refs
            guard='Preserve the original request and source. No model changes, merge or release.' if i['choice']=='evidence' else guard
        elif c['manifest']:
            tools='Studio location guide or external source builder';consumer='Location document or isolated layout manifest'
        elif data.get('packaging'):
            src=[x['declaration'] for x in data['packaging']];consumer='; '.join(y for x in data['packaging'] for y in x['consumer']);tools='Build rules and staging logs'
        elif starter:
            tools=starter['tools'];consumer=starter['deliverable']
            if data.get('wearable'):src=refs;guard+=' '+data['wearable']
        if route=='new':
            words=d.get('words',{})
            tools=words.get('tools') or 'Choose a tool for one playable sample'
            src=[words.get('source') or 'Identify the editable original']
            consumer=words.get('destination') or 'Choose a test location'
        if not eff and starter and key in ('behavior','policy'):action=starter['start'];check=starter['check']
        kind='Change' if eff else 'Decide'
        if route=='Travel' and c['roles'] and key=='entry' and i['choice']=='keep':
            kind='Keep'
            action='Keep the button at the arch. No entry changes requested.'
            consumer='Existing Sample Level crossing'
        elif c['task'] and i['choice']=='evidence':
            kind='Capture'
            action=d.get('words',{}).get('evidence') or 'Choose the missing view before requesting a recording.'
            consumer='Additional take for the same review'
        elif route=='new':
            kind='Create'
            if d.get('sampleType')=='piece':
                action='Draw the same piece at play size in three states: idle, selected and cleared. Keep its footprint fixed.'
                consumer='Board selection and removal feedback'
                check='Return a three-state sheet and mark the event that changes each state.'
            elif not eff:
                action='Sketch the player’s first action in two frames. Mark the visible consequence and where the next choice begins.'
                check='Return the two frames and name what changed.'
        elif starter and not globalRule and not (route=='Travel' and c['roles']):
            if not eff: action=starter['method']['make']
            if route=='Equipment' and data.get('wearable') and not d.get('master'):
                kind='Locate source'
                action='Trace the export procedure to the scene and skeleton it reads. Compare sleeve clearance at rest and during the reading pose on a copy.'
                check='Return the master path, rig name and the two wrist views.'
        out.append(dict(kind=kind,question=key,scope=scope,experience=i['value'],current=' '.join(c['known']) or 'No verified behavior recorded.',source=src or ['Choose an editable source before integration.'],consumer=consumer,tools=tools,preserve=guard,action=action,check=check,status='Proposed' if eff else 'Open'))
    return out

