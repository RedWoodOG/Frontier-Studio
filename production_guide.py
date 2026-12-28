"""Versioned production questions and revision ledger. No game writes."""
import json,hashlib,re,datetime
from pathlib import Path
import architecture,systems,studio,maintenance as ledger,survey

import practice,journey
VERSION='production.3'
OPS=['production_context','production_preview','production_save','production_ack','production_history']
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def question(key,title,help,role,*options,when=None):
    return dict(id=key,title=title,help=help,role=role,when=when,choices=[
        dict(id=k,result=label,tradeoff=cost,role=role,action=action,check=test)
        for k,label,cost,action,test in options])

def travel():
    return [
    question('entry','How should players enter the passage?','An entrance lets players walk back after finding the clue. Automatic entry changes that earlier direction.','Story',
      ('keep','Keep the current interaction','Players can turn back after reading.','Preserve the clue and deliberate entrance interaction.','Read, leave, return and interact once. Only the last action changes location.'),
      ('walk','Enter when walking through','Automatic travel may interrupt the walk back.','Test a crossing boundary in one isolated passage.','Approach from both sides and verify one transfer per crossing.'),
      ('read','Travel after reading','This conflicts with walking back to explore.','Resolve the walk-back conflict before changing the clue.','Compare reading and leaving in both versions.')),
    question('departure','What if progress cannot be saved before leaving?','Keeping the player here protects the last working checkpoint.','Persistence and story',
      ('retry','Stay here and let me retry','Travel waits for a successful save.','Block departure, explain the failure and offer retry.','Force a write failure. Verify the current map stays loaded, then retry once.'),
      ('leave','Let me walk away','Players must come back to try again.','Cancel the pending transfer when leaving the entrance.','Fail the save and walk away. Check that no delayed transfer occurs.')),
    question('arrival','What if the destination cannot save?','The old checkpoint can remain valid while the new one is unconfirmed.','Persistence',
      ('retry','Stay at the landing and retry','Closing now may return me to the earlier location.','Keep the previous checkpoint and offer a landing retry.','Fail the arrival write. Restart before and after a successful retry.'),
      ('return','Offer a return to safety','Returning may discard changes since departure.','Explain what is lost and offer the last valid checkpoint.','Reject and accept the return in separate disposable profiles.')),
    question('resume','Where should Continue put the player?','Consider what should survive if the game closes halfway through travel.','Menu and persistence',
      ('durable','At the last successful save','An unfinished crossing may need to be repeated.','Resolve Continue from the latest valid checkpoint.','Quit before crossing, during a failed arrival and after arrival. Verify all three locations.'),
      ('pending','Finish an interrupted crossing','This requires a recoverable record of the intended destination.','Persist a pending transfer before departure and clear it on arrival.','Interrupt twice and verify exactly one arrival with unchanged rewards.'))]

def new():
    return [
    question('finish','What will feel like success?','Start with the moment the player will remember.','Design',
      ('ending','Reach an ending','A short ending can test the story first.','Trace the final choice back to its first cause.','Show how a different choice changes the ending.'),
      ('repeat','Complete a repeatable goal','A new attempt must be possible.','Connect the last successful action to a result and reset.','Finish twice without losing or duplicating rewards.'),
      ('world','Keep a world going','Players need a reason to come back.','Keep one meaningful world change.','Leave and return to see the same change.')),
    question('action','What does the player do first?','Try a single action before planning a full level.','Interaction',
      ('choose','Make a choice','The alternatives must be distinguishable.','Offer two choices in one scene.','Choose each and compare the results.'),
      ('move','Move or use something','Controls must work at normal viewing distance.','Connect one control to one reachable object.','Try it from inside and outside reach.')),
    question('response','What should change on screen?','Make the result visible before explaining it.','Presentation',
      ('world','Something in the scene changes','The camera must show the change.','Frame the cause and result together.','Ask someone to point out the change before any label.'),
      ('result','Show a result or reward','The display must agree with the stored result.','Update one result immediately.','Repeat the action and verify the result is counted once.')),
    question('device','Where will someone try it?','This decides the first input test. You can still compare tools.','Input',
      ('phone','Phone or tablet','Touch needs enough space.','Try touch and interruption on a named device.','Resume after switching apps.'),
      ('desktop','Computer','Mouse and keyboard differ from a controller.','Specify the primary control and window size.','Complete the action in a resized window.'),
      ('pad','Controller','A controller study does not prove console delivery.','Map navigation, confirm and cancel.','Finish without a mouse.')),
    question('tool','How would you like to build the sample?','Compare iteration time, existing work and the cost of future packaging.','Production',
      ('web','Browser','Quick to share. Native packaging needs separate work.','Keep editable source in the authoring folder and integrate in the browser entry page.','Open the page in a clean browser.'),
      ('unreal','Unreal Engine','Useful for 3D. Editor setup and builds take longer.','Keep editable masters outside Content and integrate one imported asset into a test map.','Reopen the test map and exercise the action.'),
      ('custom','Use my existing tools','Check compatibility before committing.','Record the selected tool and test destination.','Reopen the editable source and run its imported copy.'))]

def generic(topic):
    t=systems.TOPICS[topic]
    return [question('behavior',t['question'],t['example'],topic,
            *[('option-'+digest(v)[:10],v,t['costs'][i],
                'Apply the choice “'+v+'” to one example. '+t['start'],t['check']) for i,v in enumerate(t['alternatives'])]),
        question('interruption','What if the action is interrupted?',t['check'],topic,
          ('restart','Go back to the last safe point','Unfinished work may be lost.','Protect the last working state.','Interrupt once and compare with the previous state.'),
          ('resume','Continue the unfinished action','The game must remember where it stopped.','Record the unfinished step.','Interrupt twice and check the result occurs once.'))]

def organization(model):
    plan=model['scan']['plan']
    moves=[x['Current path'] for x in plan['operations'] if x['Operation']=='Move']
    def choice(k,label,mode):
        alt=model['alternatives']['Gameplay'+mode]
        return (k,label,f"{len(alt['moves'])} moves, {len(alt['includes'])} include edits and {len(plan['refs'])} references to review.",'Preview all consumers in an isolated copy. '+alt['recovery'],alt['verify'])
    return [question('layout','What would make these files easier to use?','Keeping paths avoids changes to working code.','Project organization',
      ('keep','Keep current paths','Related files stay distributed.','Use the location guide. No files move.','Open all '+str(len(moves))+' listed sources.'),
      choice('group','Group together','Together'),choice('split','Separate the development walkthrough','Development')),
      question('destination','Where should the feature live?','A folder name cannot enforce release exclusions.','Project organization',
      ('Gameplay','Gameplay','Keeps it near the systems it uses.','Group by gameplay responsibility.','Resolve every include and rebuild both targets.'),
      ('Narrative','Narrative','World construction may be harder to find.','Group by story responsibility.','Check ownership and resolve every include.'),when=['layout',['group','split']])]

def review():
    return [question('decision','What should happen next?','A technical check cannot establish what the player understood.','Review',
      ('evidence','Request another view','Implementation stays on hold.','Provide the current build, camera and player-distance recording.','Identify the moment the effect becomes visible.'),
      ('sample','Ask for a change','Keep broader changes on hold.','Preserve the source and change one representative example.','Compare matched views and measure the cost.'),
      ('aspect','Keep this part','Other aspects remain open.','Request separate confirmation of this named aspect.','Record the exact build and evidence for that aspect.'))]

def source_info(scan,topic):
    refs=list(scan.get('systems',{}).get(topic,[]))
    known=[];roles=[]
    if topic=='Travel':
        for name,term,label in [('SampleDepths.inl','bool USampleLevelStory::RegisterRead','Register clue'),('SampleDepths.inl','if(I==-2){','Windlass return'),('SampleLevelStory.cpp','bool USampleLevelStory::Travel','Arch and destination'),('SampleLevelStory.cpp','ArrivalFailed = !','Arrival checkpoint')]:
            path=next((x for x in scan.get('files',{}) if x.endswith('/'+name)),None)
            if not path:continue
            file=survey.safe(Path(scan['root'])/path)
            if not file.is_file():continue
            text=file.read_text('utf-8-sig')
            if hashlib.sha256(text.encode()).hexdigest()!=scan['files'][path]['hash']:continue
            line=next((i for i,s in enumerate(text.splitlines(),1) if term in s),None)
            if line:refs.append(f'{path}:{line}');known.append(label)
        if len(known)!=4:known=[]
        if len(known)==4:
            roles=['Menu selects the resume map.','Story handles departure and arrival.','Persistence attempts to save the checkpoint.']
            known=['The register gives a clue. The arch leads underground. Return at the lift. A failed departure save blocks travel. Arrival is saved separately.']
    return refs,known,roles


def context(db,key,g,route):
    fresh=route=='new'
    model={} if fresh else architecture.model(db,key,g)
    scan=model.get('scan') or {}
    topic=route
    refs,known,roles=source_info(scan,topic)
    history=[];manifest=None;art=[];task=None
    original='' if fresh else model['milestone']
    if fresh:qs=new()
    elif route=='group' and scan.get('plan'):
        qs=organization(model)
        plan=scan['plan']
        manifest=dict(proposal=plan['source'],conflicts=plan['conflicts'],stale=plan['stale'],choices=model['choices'],
          refs=plan['refs'],layouts=model['alternatives'],paths=[r['Current path'] for r in plan['operations'] if r['Operation']=='Move'])
        refs=manifest['paths'];original='Make related files easier to find.'
        known=[f"{len(refs)} proposed moves. Keeping current paths avoids include changes."]
    elif route.startswith('review/'):
        task=int(route.split('/')[1])
        if not any(t['id']==task for t in model['tasks']):raise ValueError('Choose an existing task')
        qs=review()
        for i,b,when in db.execute('select id,body,created from entries where project=? and id>=? order by id',(key,task)):
            try:r=json.loads(b)
            except ValueError:continue
            if not isinstance(r,dict) or (i!=task and r.get('task')!=task) or not r.get('task_event'):continue
            v=r['data'];kind=r['task_event']
            if kind=='start':original=v['intent']
            if kind=='plan':known=[v.get('behavior','')]
            history.append(dict(id=i,when=when,kind=kind,text=v.get('behavior') or v.get('lesson') or v.get('build') or v.get('feedback') or v.get('intent','')))
            for f in v.get('artifacts',[]):
                if f.get('kind')=='video':art.append(dict(f,entry=i))
        refs=[x['path'] for x in art]
    elif topic in systems.TOPICS:
        qs=travel() if topic=='Travel' and roles else generic(topic)
        if topic==architecture.SAVE:
            qs+=[question('replacement','When should a new journey replace the last one?','Check the replacement before retiring a working checkpoint.','Persistence',
                ('separate','Keep journeys separate','Players choose which journey to load.','Create a different slot and keep the old one readable.','Cancel creation and reopen the old slot.'),
                ('verified','After the new journey can reload','Both records need space during the transition.','Write a replacement and verify it before retiring the original.','Interrupt before verification and reopen the previous checkpoint.'))]
        qs=journey.questions(question,bool(roles),qs) if topic=='Travel' else practice.extend(topic,qs,question)
        if not known:known=[v['why'] for v in scan.get('findings',[]) if v['system']==topic]
    else:raise ValueError('Choose an available production workflow')
    scope=[key,g['root'],route]
    risks=[v['title'] for v in scan.get('findings',[]) if v['priority'].startswith('Critical')]
    source=dict(stamp=scan.get('stamp'),observed=scan.get('when'),revision=model.get('revision',0),taskEvent=history[-1]['id'] if history else None,version=VERSION)
    data={} if fresh else journey.project_data(g,scan,topic,refs)
    if roles:
        known=['Read the logbook, walk back to the marked gate and press the interaction button. You can turn away before entering.']
        if not data.get('load'):next(q for q in qs if q['id']=='loading')['help']='Check the actual load and first controllable frame separately.'
    if data.get('assets'):source['assets']=digest(data['assets'])
    source['goal']=digest(original)
    source['procedure']=digest([qs,systems.TOPICS.get(topic)])
    return dict(projectData=data,id=digest(scope),scope=scope,source=source,refs=refs,original=original,known=known,roles=roles,questions=qs,
        risks=risks,history=history,media=art,manifest=manifest,task=task,accepted=model.get('approved',{}).get(topic),previous=model.get('records',{}).get(topic),starter=systems.TOPICS.get(topic))

def active(q,d):
    w=q['when']
    return not w or d.get('answers',{}).get(w[0],{}).get('choice') in w[1]

def preview(c,d):
    if not isinstance(d,dict) or len(json.dumps(d))>120000:raise ValueError('Check draft size.')
    journey.validate_pin(c,d)
    answers=d.get('answers',{});items=[];unresolved=[];actions=[];checks=[];roles=[];effects=[];warnings=[]
    fields={k:[] for k in ['owner','requirements','failure','verification','next']}
    for q in c['questions']:
        if not active(q,d):continue
        key=q['id'];a=answers.get(key,{})
        val=a.get('choice','open')
        chosen=next((v for v in q['choices'] if v['id']==val),None)
        if key=='methods' and chosen and a.get('choices'):
            opts=[v for v in q['choices'] if v['id'] in a['choices']]
            if chosen not in opts or len(opts)!=len(a['choices']):raise ValueError('Check travel methods.')
            chosen=dict(chosen,**{k:' '.join(v[k] for v in opts) for k in ('result','tradeoff','action','check')})
        if not chosen and val not in ('custom','open'):raise ValueError('Unsupported choice')
        text=chosen['result'] if chosen else a.get('custom','') if val=='custom' else 'Open'
        if not chosen and val=='custom' and text.strip() and a.get('confirmedText')==text and a.get('interpretation','').strip() and a.get('confirmedMeaning')==a['interpretation']:
            chosen=dict(id='confirmed-custom',result=text,tradeoff='Owner supplied direction',role=q['role'],action=a['interpretation'],check='Compare the recorded outcome with the confirmed direction. '+q['help'])
        if not chosen:unresolved.append(key)
        item=dict(question=key,prompt=q['title'],condition=q['when'],choice=val,value=text,reason=a.get('reason',''),alternatives=q['choices'],effect=chosen)
        items.append(item)
        if key=='entry' and val=='read' and not a.get('reason','').strip():unresolved.append('walk-back conflict')
        if key=='entry' and val=='read':warnings.append('Automatic entry needs review against the earlier walk-back direction.')
        target='failure' if key in ('interruption','arrival','departure') else 'requirements'
        if key=='decision' and val=='aspect' and not any(d.get('words',{}).get(k,'').strip() for k in ('aspect','focus')):unresolved.append('name the aspect')
        if chosen:
            effects.append((target,chosen['result']+'. '+chosen['action']))
            roles.append(q['role']);actions.append(chosen['action']);checks.append(chosen['check'])
            for field in ('owner',target,'verification','next'):fields[field].append(key)
    suggested=dict(owner=', '.join(dict.fromkeys(roles)) or 'Confirm responsibility after choosing behavior.',
        requirements='\n'.join(v for k,v in effects if k=='requirements'),failure='\n'.join(v for k,v in effects if k=='failure'),
        verification='\n'.join(checks),next='\n'.join(actions) or 'Inspect existing work and clarify open choices.')
    if c['starter']:
        recipe=c['starter']
        if recipe['start'] not in suggested['next']:suggested['next']=recipe['start']+'\n'+suggested['next']
        if recipe['check'] not in suggested['verification']:suggested['verification']+='\n'+recipe['check']
        suggested['failure']+='\n'+recipe['commonFailure']+'. '+recipe['recovery']
    if c['scope'][2]=='new':
        details=d.get('words',{})
        suggested['next']+='\n'+'\n'.join(str(details[k]) for k in ('source','destination','tools') if details.get(k))
    if not suggested['failure']:suggested['failure']='Keep the last working version available. Revert the isolated sample if the check fails.'
    overrides=d.get('overrides',{})
    conflicts=[k for k,v in overrides.items() if k in suggested and v['base']!=suggested[k]]
    result={k:overrides[k]['value'] if k in overrides else v for k,v in suggested.items()}
    manifest=c['manifest'];operation=None
    if manifest:
        pick={x['question']:x['choice'] for x in items}
        if pick['layout']=='keep':
            operation=dict(guide=manifest['paths'],moves={},includes=[],proposal=manifest['proposal'],status='Location guide only')
        elif pick.get('destination') in ('Gameplay','Narrative'):
            name=pick['destination']+('Together' if pick['layout']=='group' else 'Development')
            dest=Path(__file__).parent/'rehearsals'/c['id'][:12]
            operation=dict(manifest['layouts'][name],proposal=manifest['proposal'],scope=c['scope'],stamp=c['source'],status='Preview. External builder required for live changes.',
                exclusions=['Archived evidence','Generated outputs','Engine assets','Save identifiers','Module names'],deferred=manifest['stale']+manifest['conflicts'],
                backupProposal=str(dest/'original'),restoreProposal=str(dest/'restored'),
                references=[dict(index=i,path=x,classification=manifest['choices'].get(str(i),'Unknown')) for i,x in enumerate(manifest['refs'])])
    words=d.get('words',{})
    title=c['scope'][2]
    if c['scope'][2]=='new':
        for word in ('idea','source','destination'):
            if not words.get(word,'').strip():unresolved.append(word)
    lines=[{'group':'File organization','new':'First playable'}.get(title,'Review task #'+str(c['task']) if c['task'] else title),'Draft only. No changes or release authorized.',c['scope'][1],c['original'],*warnings,*c['risks']]
    lines.extend(k+'\n'+v for k,v in words.items() if v)
    lines.extend((('Whole game — ' if x['question'] in journey.GLOBAL else 'This crossing — ') if title=='Travel' else '')+x['prompt']+'\n'+x['value']+('\n'+x['reason'] if x['reason'] else '') for x in items)
    if title=='Travel':
        if answers.get('policy'):lines.append('Earlier travel preference retained for comparison only. '+json.dumps(answers['policy']))
        if c['roles']:
            target=d.get('scopeTarget','')
            lines.append('Sample Level arch to underground landing only. Windlass and other destinations unchanged.')
            if answers.get('entry',{}).get('choice') in ('read','walk','custom'):
                if target!='local':unresolved.append('confirm local scope')
                lines.append('Local exception proposed.' if target=='local' else 'Scope pending. Hold entrance edits.')
            if data:=c['projectData'].get('load'):lines.append(data)
    if d.get('pin'):lines.append('Pinned recording '+json.dumps(d['pin'],ensure_ascii=False))
    if c['task'] and answers.get('decision',{}).get('choice')=='evidence':
        lines.append('Evidence only. No edits to the game. Keep the current implementation and framing available.')
        if not words.get('evidence','').strip():unresolved.append('requested view')
    if c['projectData'].get('packaging'):lines.append(json.dumps(c['projectData']['packaging'],indent=2))
    fieldlabels=dict(owner='Suggested responsibility',requirements='Required behavior',failure='Failure and recovery',verification='What to check',next='Next assignment')
    lines.extend(fieldlabels[k]+(' (edited)' if k in overrides else '')+'\n'+v for k,v in result.items())
    if unresolved:lines.append('Clarify before dependent work or interpreting custom wording: '+', '.join(unresolved))
    if conflicts:lines.append('Reconcile overrides: '+', '.join(conflicts))
    if operation:lines.append(json.dumps(operation,ensure_ascii=False,indent=2))
    if c['accepted']:lines.extend(['Accepted record #'+str(c['accepted']['id']),c['accepted']['fields'].get('requirements','')])
    steps=[]
    if c['starter']:
        recipe=c['starter']
        for step in recipe['steps']:
            ident=digest([title,step])[:16]
            steps.append(dict(id=ident,action=step,reported=d.get('progress',{}).get(ident) is True))
        lines.extend([recipe['title'],*[(('Reported done. ' if x['reported'] else 'To do. ')+x['action']) for x in steps],
            *['Research '+x[1] for x in recipe['sources']]])
    if c['task']:lines.extend(['Task #'+str(c['task']),*c['known'],'Player comprehension requires owner review.'])
    if c['projectData'].get('wearable'):lines.append(c['projectData']['wearable'])
    lines.extend(c['refs'] if not manifest else [])
    lines.append('Evidence version '+json.dumps(c['source'],ensure_ascii=False))
    if d.get('sampleType')=='piece' and title=='new':
        lines.append('First artifact: show the same puzzle piece at play size while idle, selected and cleared. Identify the event behind each change.')
    if d.get('master') and title=='Equipment':
        candidates=[x['path'] for x in c['projectData'].get('assets',[]) if x['role']=='Possible master']
        if d['master'] not in candidates:
            unresolved.append('Reconfirm the source master against the current project')
            lines.append('Previous master no longer in the current inventory. Hold import.')
        else: lines.append('Owner-selected candidate (export lineage unverified): '+d['master'])
    for ret in d.get('returns',[]):
        if not isinstance(ret,dict) or not str(ret.get('label','')).strip():raise ValueError('Name the returned work.')
        lines.append('Owner-reported work (unverified) · '+ret['label']+'\n'+ret.get('path','')+'\n'+ret.get('next',''))
    for note in d.get('annotations',[]):
        journey.validate_pin(c,{'pin':note['pin']})
        lines.append('Review note only · '+note['text']+'\n'+json.dumps(note['pin'],ensure_ascii=False))
    work=journey.actions(c,d,items)
    if title=='new' and not any(x['status']=='Proposed' for x in work):
        lines.append('First working step: '+work[0]['action'])
    for w in work:
        if w['kind']=='Keep':
            lines.append(w['action'])
        elif w['status']=='Proposed':
            lines.extend([w['scope']+' — '+w['experience'],w['tools'],*w['source'],w['consumer'],w['preserve'],w['action'],w['check']])
    return dict(steps=steps,work=work,brief='\n\n'.join(x for x in lines if x),fields=result,suggested=suggested,contributions=fields,
                decisions=items,unresolved=unresolved,warnings=warnings,conflicts=conflicts,operation=operation)

def run(db,key,g,action,a,desktop):
    writing=action in ('production_save','production_ack')
    if writing and not db.in_transaction:db.execute('begin immediate')
    route=a['route']
    c=context(db,key,g,route)
    store='production/'+c['id']
    rows=studio.local(db,store,[])
    head=rows[-1]['revision'] if rows else 0
    if action=='production_history':return dict(revisions=rows)
    if action=='production_context':
        prepared=[r for r in reversed(rows) if r['event']=='handoff']
        return dict(c,handoff=prepared[0] if prepared else None,priorHandoff=next((r for r in prepared if r['revision']!=head),None),latest=rows[-1] if rows else None,acknowledged=next((r for r in reversed(rows) if r.get('ack')),None))
    if action=='production_preview':return preview(c,a['draft'])
    if a.get('id')!=c['id'] or a.get('source')!=c['source'] or head!=a.get('previous'):
        raise ValueError('Project, inspection or revision changed. Compare the latest record before continuing.')
    if action=='production_ack':
        sent=next((r for r in reversed(rows) if r['event']=='handoff'),None)
        if desktop or not sent or a.get('digest')!=sent['digest'] or not a.get('builder','').strip():raise ValueError('Acknowledge the exact prepared handoff from the builder client.')
        row=dict(rows[-1],ack=dict(builder=a['builder'],when=now(),revision=sent['revision'],brief=sent['brief']),event='acknowledged')
    else:
        if not desktop or a.get('event') not in ('draft','pause','handoff'):raise ValueError('Save the draft from Studio.')
        d=a['draft'];journey.validate_pin(c,d,True);v=preview(c,d)
        verified=set()
        for note in d.get('annotations',[]):
            pin=note['pin']
            identity=(pin['sha256'],pin['entry'],pin['path'])
            if identity not in verified:
                journey.validate_pin(c,{'pin':pin},True)
                verified.add(identity)
        if a.get('brief')!=v['brief']:raise ValueError('The preview changed. Review it again.')
        if a['event']=='handoff' and v['conflicts']:raise ValueError('Resolve conflicting edits first.')
        row=dict(v,event=a['event'],source=c['source'],scope=c['scope'],draft=d,original=c['original'],evidence=c['refs'],digest=digest(v['brief']))
    row.update(previous=head,revision=head+1,when=now())
    if key:
        row['entry']=ledger.append(db,key,'evidence',dict(frontier='Work',title=route+' '+row['event'],text=row['brief'],production=dict(id=c['id'],revision=head+1,task=c['task'],previous=head,event=row['event'],digest=row['digest'])))
    studio.store(db,store,rows+[row])
    return dict(revision=head+1,digest=row['digest'])

