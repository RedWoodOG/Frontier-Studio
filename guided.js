const Guided=(()=>{
 let layout
 const labels={owner:'Responsible system',requirements:'Required behavior',failure:'Failure and recovery',verification:'How to verify',next:'Next assignment'}
 const takeLayout=k=>{const x=layout;layout=null;return x?.key===k?x:null}
 function download(name,value){
  const a=document.createElement('a')
  a.download=name;a.href=URL.createObjectURL(new Blob([value],{type:'text/plain'}))
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500)
 }
 function open(route,game='',mode){
  if(route==='travel')route='Travel'
  if(route==='wheel')route='review/'+games[game]?.tasks[0]?.id
  if(route==='new')game=''
  if(game&&!games[game])return navigate('home')
  if(game&&projects[game]){project=game;$('#projects').value=game}
  const url=new URL(location.href)
  mode=mode||(url.searchParams.get('guide')===route&&url.searchParams.get('depth'))||level()||'Guided'
  page='guided';task=0;Architecture.clearPreview()
  const dest=route.startsWith('review/')?'work':'setup'
  all('nav button').forEach(b=>{b.classList.toggle('active',b.dataset.page===dest);if(b.dataset.page===dest)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')})
  if(game&&!projects[game]){
   document.querySelector('.logo').insertAdjacentHTML('afterend','<select id="arcPreview" aria-label="Saved project">'+Object.values(games).map(g=>selectOption(g.id,g.name,game)).join('')+'</select>')
   document.querySelector('#arcPreview').onchange=e=>Architecture.open(e.target.value)
  }
  history.replaceState(null,'','/?'+new URLSearchParams({guide:route,game,depth:mode}))
  view.innerHTML='<div id="planning"></div>'
  $('#depth').hidden=true
  return mount($('#planning'),route,game,mode,()=>{history.replaceState(null,'','/');return game?Architecture.open(game):navigate('home')},true)
 }
 async function mount(box,route,game,mode,back,solo=false){
  const fresh=route==='new',review=route.startsWith('review/'),group=route==='group'
  const live=!!(front.complete&&projects[game]),canSave=live||fresh
  const call=(action,opts={})=>api('frontier',{action,project:game,options:{route,preview:!live,...opts}})
  const get=()=>call('production_context')
  const el=id=>box.querySelector('#'+id)
  const listen=(id,fn)=>{const node=el(id);if(node)node.onclick=async()=>{node.disabled=true;try{await fn()}catch(e){fail(e.message)}finally{node.disabled=false}}}
  const fail=message=>{if(el('status18')){el('status18').textContent=message;el('status18').className='warn18'}else toast(message)}
  try{
   let c=await get(),clips=[],version=0,notice='',busy=false
   if(!box.isConnected)return
   const storage='production18/'+c.id
   const goal=JSON.parse(sessionStorage.getItem('goal16/'+game+'/'+route)||'null')
   let cache=JSON.parse(sessionStorage.getItem(storage)||'null')
   let d=structuredClone(cache?.draft||c.latest?.draft)||{answers:{},words:{},overrides:{},history:[],step:0,part:'decide'}
   if(goal&&!d.words.goal)d.words.goal=goal.join('\n')
   const title=fresh?'Start with an idea':review?'Review delivery':group?'Organize files':route
   if(!cache&&!c.latest&&c.previous){
    const old=c.previous.fields
    for(const k in labels)if(old[k])d.overrides[k]={value:old[k],base:null}
   }
   if(d.questionId){const i=questions().findIndex(q=>q.id===d.questionId);if(i>=0)d.step=i}
   else if(c.latest?.decisions?.[d.step]){const i=questions().findIndex(q=>q.id===c.latest.decisions[d.step].question);if(i>=0)d.step=i}
   let base=cache?.source||c.latest?.source||c.source,previous=cache?.revision??c.latest?.revision??0
   let conflict=()=>JSON.stringify(base)!==JSON.stringify(c.source)||previous!==(c.latest?.revision||0)
   function remember(){
    d.questionId=questions()[d.step]?.id
    try{sessionStorage.setItem(storage,JSON.stringify({draft:d,source:base,revision:previous}))}
    catch{fail('Browser recovery is unavailable. Export a copy before closing.')}
   }
   function questions(){return c.questions.filter(q=>!q.when||q.when[1].includes(d.answers[q.when[0]]?.choice))}
   function answer(q){return d.answers[q.id]??={}}
   const names=()=>questions().map(q=>q.title)
   const globalQ=q=>['methods','discovery','returnRule'].includes(q.id)
   function choose(q,id){
    const prior=answer(q)
    if(prior.choice&&prior.choice!==id)d.history.push({question:q.id,answer:{...prior},when:new Date().toISOString()})
    if(review&&prior.choice!==id){
     d.history.push({previousFeedback:{...d.words},when:new Date().toISOString()})
     for(const k of ['feedback','preserve','aspect','evidence'])delete d.words[k]
    }
    if(q.id==='entry'&&prior.choice!==id)delete d.scopeTarget
    let choices=[]
    if(q.id==='methods'&&q.choices.some(v=>v.id===id)){
     const old=prior.choices||[]
     choices=old.includes(id)?old.filter(x=>x!==id):[...old,id]
     id=choices[0]||'open'
    }
    d.answers[q.id]={...prior,choice:id,choices}
    for(const hidden of c.questions.filter(x=>!questions().includes(x)&&d.answers[x.id])){
     d.history.push({question:hidden.id,answer:d.answers[hidden.id],when:new Date().toISOString()})
     delete d.answers[hidden.id]
    }
    d.step=questions().indexOf(q);remember();if(el('next18'))el('next18').disabled=true;paint().catch(e=>fail(e.message))
   }
   function word(id,label,area=false){
    return field('word_'+id,label,d.words[id]||'',area)
   }
   function panel(q,i){
    const a=answer(q),chosen=q.choices.find(x=>x.id===a.choice)
    const opts=[...q.choices,{id:'custom',result:'My own approach'},{id:'open',result:'Leave open'}]
    const choices=mode==='Guided'||q.id==='methods'?opts.map(v=>'<button class="pick18" data-id="'+q.id+'" data-choice="'+esc(v.id)+'" aria-pressed="'+(a.choice===v.id||!!a.choices?.includes(v.id))+'"><strong>'+esc(v.result)+'</strong>'+(v.tradeoff?'<span>'+esc(v.tradeoff)+'</span>':'')+'</button>').join(''):
     '<select aria-label="'+esc(q.title)+'" data-q="'+q.id+'"><option value="">Choose an answer</option>'+opts.map(v=>selectOption(v.id,v.result,a.choice)).join('')+'</select>'
    return '<section class="decision18">'+(route==='Travel'?'<strong class="scope19">'+(globalQ(q)?'Across the game. Existing routes stay unchanged.':c.roles.length?'Sample Level entrance':'Example route')+'</strong>':'')+'<h2 tabindex="-1">'+esc(q.title)+'</h2>'+choices+
      (a.choice==='custom'?field('custom_'+q.id,'Your exact wording',a.custom||'',true)+field('interpretation_'+q.id,'How should this work in play?',a.interpretation||'')+btn('confirm_'+q.id,'Confirm this meaning')+'<p id="meaning_'+q.id+'">'+(a.custom&&a.confirmedText===a.custom&&a.confirmedMeaning===a.interpretation?'Meaning confirmed.':'Interpretation stays open until you confirm it.')+'</p>':'')+
      (q.id==='loading'&&a.choice==='continuous'&&c.projectData.load?'<p>'+esc(c.projectData.load)+'</p>':'')+
      (q.id==='entry'&&['walk','read','custom'].includes(a.choice)?'<p>Only the marked arch to the underground landing would change. Keep the windlass and all other routes.</p>'+btn('local20',d.scopeTarget==='local'?'Local exception selected':'Limit to this entrance')+btn('rules20','Review game-wide rules'):'')+
      (chosen&&mode!=='Guided'?'<p>'+esc(mode==='Guided'?chosen.action:chosen.tradeoff+' '+chosen.action)+'</p>'+detail('What to check','<p>'+esc(chosen.check)+'</p>'):'')+
      detail('Help me decide','<p>'+esc(q.help)+'</p>'+opts.filter(v=>v.check).map(v=>'<p><b>'+esc(v.result)+'</b><br>'+esc(v.tradeoff)+' '+esc(v.check)+'</p>').join(''))+
      detail('Why this choice?',field('reason_'+q.id,'Reason or correction',a.reason||'',true))+'</section>'
   }
   function intro(q){
    if(fresh)return (q.id==='finish'?word('idea','In your own words',true)+word('references','References or original files')+'<label>First working material<select id="material21">'+selectOption('','Idea or written scene',d.sampleType||'')+selectOption('piece','Puzzle piece artwork',d.sampleType||'')+'</select></label>':'')+
      (q.id==='tool'?word('source','Editable source')+word('destination','Where the game will use it')+word('tools','Preferred tools'):'')
    if(review){
     const outcome=d.answers.decision?.choice
     return (d.pin?'<h3>What are you judging?</h3><div class="row">'+(clips.some(x=>x.timings.length)?['Receiving taps','Wheel and hand contact','Confirmation timing','Camera visibility','Another aspect']:['Player action','Result','Timing','Another aspect']).map(x=>'<button data-aspect="'+x+'" aria-pressed="'+(d.words.focus===x)+'">'+x+'</button>').join('')+'</div>'+(d.words.focus==='Another aspect'?word('other','Describe the aspect'):''):'')+'<p id="moment19">'+esc(d.words.moment||'')+'</p>'+
       (outcome==='aspect'&&!d.words.focus?word('aspect','What should stay as delivered?'):outcome==='sample'?word('preserve','What should stay?')+word('feedback','What should change?',true):outcome==='evidence'?word('evidence','What should the next recording show?',true)+'<p>Only request footage. Keep this build unchanged.</p>':'')+
       detail('Add a note',word('note','Additional feedback',true))
    }
    return ''
   }
   function technical(p){
    return Object.entries(labels).map(([k,label])=>'<div class="tech18">'+field('override_'+k,label,p.fields[k],true)+'<div><b>Suggestion</b><p>'+esc(p.suggested[k]||'Waiting for a choice.')+'</p>'+
     '<small>'+esc(p.contributions[k].join(', '))+'</small>'+(d.overrides[k]?btn('reset_'+k,'Use suggestion'):'')+'</div></div>').join('')
   }
   function media(){
    const takes=clips.map((v,i)=>selectOption(String(i),takeName(v),String(d.take||0))).join('')
    return '<section id="media18"><p class="warn18" role="status" id="pinnedTake20"></p><div class="players19"><div><label><span id="role21">Recording</span><select id="take18">'+takes+'</select></label><video controls preload="auto" id="clip18"></video></div><div id="other19" hidden><label><span id="otherRole21">Compare with</span><select id="pair19">'+takes+'</select></label><video controls muted id="second19"></video>'+btn('noteB21','Add note on right take')+'</div></div>'+
     '<div class="row time19"><span id="clock19"></span><span id="length19"></span>'+btn('pin18',d.pin?'Move main pin':'Pin this moment')+btn('noteA21','Add note on this take')+(d.pin?btn('backPin21','Return to main pin'):'')+btn('full20','Full screen')+detail('Set an optional end time','<label>End in seconds<input type="number" id="end20" step="any" min="0"></label>')+(clips.length>1?btn('pairOn19','Compare takes'):'')+'</div><div id="marks18" class="row"></div>'+
     '<div id="match19" hidden><p>Pause each recording at the same action. Set the alignment before playing together.</p>'+btn('align19','Align these moments')+btn('play19','Play together')+'<span id="offset19"></span></div>'+
     '<div id="notes21"></div>'+detail('Recording details','<p id="note19"></p><label>Locate another recording<input type="file" accept="video/*" id="locate18"></label>'+(live?btn('compare18','Open full comparison'):''))
     +'</section>'
   }
   function takeName(v){
    return [v.path.split(/[\\/]/).slice(-3).join('/'),v.build].filter(Boolean).join('   ')
   }
   function attachReview(){
    const pick=el('take18'),video=el('clip18'),second=el('second19'),pair=el('pair19')
    let take,offset=0,linked=false,aligned=false
    listen('full20',()=>video.requestFullscreen())
    el('play19').disabled=true
    const timing=v=>Number.isFinite(v)?v.toFixed(2)+' s':'Loading'
    function clock(){
     el('clock19').textContent='Selected time '+timing(video.currentTime)
     el('length19').textContent='Recording length '+timing(video.duration)
     if(linked&&!second.paused&&Math.abs(second.currentTime-video.currentTime-offset)>.12)second.currentTime=Math.max(0,video.currentTime+offset)
    }
    function stop(){linked=false;video.pause();second.pause();el('play19').textContent='Play together'}
    video.onpause=second.onpause=()=>{if(linked)stop()}
    video.ontimeupdate=video.onseeked=video.onloadedmetadata=clock
    function role(v,other=false){
     const path=v.path.toLowerCase().replaceAll('\\','/')
     if(/(^|\/)candidate\//.test(path))return 'Candidate'
     if(/(^|\/)original\//.test(path))return 'Earlier'
     return other?'Compare with':'Recording'
    }
    function locatePin(pin){
     const i=clips.findIndex(v=>pin.entry===v.entry&&pin.path===v.path&&pin.sha256===v.sha256)
     if(i<0)throw Error('Source changed. Original note preserved.')
     load(i);video.currentTime=pin.seconds;d.resumeClip=pin.sha256;d.playhead=pin.seconds;remember()
    }
    listen('backPin21',()=>locatePin(d.pin))
    function showNotes(){
     el('notes21').innerHTML=(d.annotations||[]).map((n,i)=>'<div class="annotation21">'+btn('jump21_'+i,n.pin.path.split(/[\\/]/).pop()+' · '+timing(n.pin.seconds))+'<p>'+esc(n.text)+'</p></div>').join('')
     ;(d.annotations||[]).forEach((n,i)=>listen('jump21_'+i,()=>locatePin(n.pin)))
    }
    function addNote(v,player){
     stop()
     if(!v?.sha256||!Number.isFinite(player.duration))throw Error('Load a verified recording before adding a note.')
     const pin={entry:v.entry,sha256:v.sha256,path:v.path,seconds:player.currentTime,duration:player.duration}
     dialog('<h2>'+esc(role(v))+' · '+timing(pin.seconds)+'</h2><p>'+esc(pin.path)+'</p>'+field('annotation21','Observation for this take','',true)+btn('annotate21','Add to draft','primary'))
     on('annotate21',()=>{
      const text=val('annotation21').trim()
      if(!text)throw Error('Add an observation first.')
      ;(d.annotations??=[]).push({pin,text})
      remember();modal.close();showNotes();el('status18').textContent='Note added to draft. Save for later to retain it.'
     })
    }
    showNotes()
    listen('noteA21',()=>addNote(take,video))
    listen('noteB21',()=>addNote(clips[+pair.value],second))
    function compare(v){
     el('otherRole21').textContent=role(v,true)
     stop();aligned=false;el('play19').disabled=true;offset=0;second.src=v.url+'?'+token;el('offset19').textContent='Alignment pending'
    }
    function load(i){
     stop();el('end20').value='';take=clips[i];d.take=i;d.takeId=take.sha256;video.src=take.url+'?'+token;pick.value=String(i)
      if(d.resumeClip===take.sha256&&d.playhead>0)video.currentTime=d.playhead
     el('role21').textContent=role(take)
     el('note19').textContent='Build '+(take.build||'unknown')+' · Media SHA-256 '+take.sha256+' · Original ledger note (reported)  '+take.look
     el('marks18').replaceChildren()
     video.onloadedmetadata=()=>{
     clock()
     if(!take.timings?.length||Math.abs(video.duration-330/30)>.016||take.timings.some(x=>x>=video.duration||x<0||!Number.isInteger(x*30)))return
     el('marks18').innerHTML=take.timings.map((x,j)=>btn('mark'+j,['Taps dry','Flow visible','Message'][j]+' at '+x+' s')).join('')
     if(take.timings.length)el('marks18').insertAdjacentHTML('afterbegin','<span>Reported events</span>')
     take.timings.forEach((x,j)=>listen('mark'+j,()=>{stop();video.currentTime=x;clock()}))
     }
     if(el('pinnedTake20'))el('pinnedTake20').textContent=d.pin&&d.pin.sha256!==take.sha256?'Your note is pinned to another take at '+timing(d.pin.seconds)+'. Return to the main pin or add an independent note.':''
     const other=clips.findIndex((v,n)=>n!==i&&v.entry===take.entry&&v.build!==take.build)
     pair.value=String(other>=0?other:i?0:1)
     if(clips.length>1&&!el('other19').hidden)compare(clips[+pair.value])
     remember()
    }
    if(clips.length){load(Math.max(0,clips.findIndex(x=>x.sha256===d.takeId)));pick.onchange=()=>load(+pick.value)}
    else{pick.disabled=true;el('note19').textContent='No matching recording. Locate a file to review.';el('locate18').closest('details').open=true}
    listen('pairOn19',()=>{
     const next=el('other19').hidden;el('other19').hidden=el('match19').hidden=!next
     el('pairOn19').textContent=next?'One recording':'Compare takes'
     if(next)compare(clips[+pair.value]);else stop()
    })
    const before='c7a2e30f9ef28461e5b1f83637d24499f9db9df0fdc7f1d5818e6bfa1ea09c9a'
    const after='e34236e84f0df9e6896349172068df9f19091acf732cd5de514ecc63cce22653'
    const original=clips.findIndex(v=>v.entry===82&&v.sha256===before)
    const revised=clips.findIndex(v=>v.entry===82&&v.sha256===after)
    if(original>=0&&revised>=0){
     el('pairOn19').insertAdjacentHTML('afterend',btn('baseline20','Compare earlier and revised gameplay'))
     listen('baseline20',()=>{
      load(revised);pair.value=String(original)
      el('other19').hidden=el('match19').hidden=false
      el('pairOn19').textContent='One recording'
      compare(clips[original])
     })
    }
    pair.onchange=()=>compare(clips[+pair.value])
    listen('align19',()=>{stop();aligned=true;el('play19').disabled=false;offset=second.currentTime-video.currentTime;el('offset19').textContent='Second recording offset '+timing(offset)})
    listen('play19',async()=>{
     if(!aligned)throw Error('Choose the same event in both recordings first.');if(linked)return stop()
     if(pair.value===pick.value&&take.path)throw Error('Choose a different recording.')
     if(video.currentTime+offset<0||video.currentTime+offset>=second.duration)throw Error('Move into the overlapping portion first.')
     second.currentTime=video.currentTime+offset
     try{await Promise.all([video.play(),second.play()]);linked=true;el('play19').textContent='Pause both'}catch(e){stop();throw e}
    })
    listen('pin18',async()=>{
     if(!take||!Number.isFinite(video.duration))throw Error('Load a recording first.')
     stop()
     if(!take.sha256)throw Error('Local preview only. Pin a fingerprinted task recording.')
     const end=el('end20').value
     if(end&&(+end<video.currentTime||+end>video.duration))throw Error('End must follow the selected time within this take.')
     if(d.pin){
      if(!confirm('Move the main pin? The previous pin and feedback stay in review history. Additional notes stay on their original takes.'))return
      d.history.push({pin:d.pin,words:{...d.words},answer:d.answers.decision})
      if(d.pin.sha256!==take.sha256){
       for(const key of ['focus','other','aspect','feedback','preserve','evidence','note'])delete d.words[key]
       delete d.answers.decision
      }
     }
     d.pin={entry:take.entry,sha256:take.sha256,path:take.path,seconds:video.currentTime,duration:video.duration,...(end?{end:+end}:{})}
     d.resumeClip=take.sha256;d.playhead=video.currentTime
     d.words.moment=(take.path||take.name)+' at '+timing(video.currentTime)+' of '+timing(video.duration)
     if(!el('other19').hidden&&Number.isFinite(second.duration))d.words.moment+=' compared with '+clips[+pair.value].path+' at '+timing(second.currentTime)
     d.part='decide';notice='Moment pinned to this draft';remember();await paint()
    })
    el('locate18').onchange=e=>{
     const file=e.target.files[0];if(!file)return
     stop();el('role21').textContent='Local preview';video.onloadedmetadata=clock;take=file;pick.selectedIndex=-1;el('marks18').replaceChildren();el('note19').textContent=file.name+' (local, timing unverified)'
     const url=URL.createObjectURL(file);video.src=url;video.addEventListener('loadeddata',()=>URL.revokeObjectURL(url),{once:true})
    }
   }


   async function paint(focus=false){
    const t=++version
    const p=await call('production_preview',{draft:d})
    if(t!==version||!box.isConnected)return
    const qs=questions();d.step=Math.max(0,Math.min(qs.length-1,d.step||0))
    const q=qs[d.step],guided=mode==='Guided',decide=d.part==='decide'
    const warning=[...p.warnings]
    if(d.pin&&!clips.some(x=>x.sha256===d.pin.sha256&&x.path===d.pin.path&&x.entry===d.pin.entry))warning.push('The pinned recording is unavailable. No event times transfer. Pin a verified recording before saving.')
    const travel=route==='Travel',local=travel&&c.roles.length&&!globalQ(q)
    const heading=local?'Entering the Sample Level':travel&&globalQ(q)?'How travel works across the game':title
    const stopHere=local&&globalQ(qs[d.step+1]||{})
    const next=qs[d.step+1]
    const nextName=({departure:'If saving fails',loading:'Loading',arrival:'Saving at the landing',success:'Successful arrival',resume:'Interrupted arrival',discovery:'Discovery',returnRule:'Returning'})[next?.id]||next?.title
    const risk=c.risks.length?'<details '+(['Platform packaging','Persistence and recovery','Release management'].includes(route)?'open':'')+'><summary>New Journey risk</summary>'+pre(c.risks)+'</details>':''
    const state21=c.latest?'Saved r'+c.latest.revision+(c.handoff?' · '+(c.acknowledged?.ack?.revision===c.handoff.revision?'Acknowledged':'Prepared')+' r'+c.handoff.revision:''):'No saved revision'
    const memory=detail(state21+' · Memory','<p>Temporary edits stay in this tab until it closes. Export creates a file only. A saved draft is available after reopening. Preparing a brief sends nothing.</p>'+pre([c.accepted?'Approved #'+c.accepted.id:'No approved system rule',c.acknowledged?'Builder acknowledged #'+c.acknowledged.ack.revision:'No acknowledgment'].join('\n')))
    const example=c.roles.length>0
    const scopeSteps=example?qs.filter(x=>globalQ(x)===globalQ(q)):qs
    const current=c.previous?.fields?.requirements
    const titleBar='<div class="row between"><h2>'+esc(heading)+'</h2><div class="row">'+(solo?'<select aria-label="Amount of guidance" id="mode18">'+opts(styles,mode)+'</select>':'')+btn('exit18',solo?'Back':'System library')+'</div></div>'
    const info=(fresh?'':'<p class="goal18">'+esc(d.words.goal||c.original)+'</p>')+
     (c.latest&&c.latest.decisions?.length?detail('Last recorded choices',pre(c.latest.decisions.map(x=>x.prompt+' '+x.value).join('\n'))):'')+
     (current?detail((c.previous.approved?'Accepted requirement':'Earlier proposal')+' #'+c.previous.id,pre(c.previous.fields)):'')+
     (c.accepted&&c.accepted.id!==c.previous?.id?detail('Accepted requirement #'+c.accepted.id,pre(c.accepted.fields)):'')+
     (warning.length?'<p class="warn18">'+esc(warning.join('. '))+'</p>':'')+
     (c.latest?'<p>Revision '+c.latest.revision+' was saved at '+esc(c.questions.find(x=>x.id===c.latest.decisions[c.latest.draft.step]?.question)?.title||'Review brief')+'</p>':'')+
     (c.handoff?detail('Latest prepared handoff #'+c.handoff.revision,pre(c.handoff.brief)):'')+
     (c.acknowledged?detail('Last acknowledged handoff #'+c.acknowledged.ack.revision,pre(c.acknowledged.ack.brief)):'')
    const facts='<div class="facts18">'+(review?'<h3>Builder proposal</h3>':'')+
     '<p>'+esc(c.known.join(' ')||(fresh?'Start with the result and work back to one playable action.':review?'No interpretation recorded.':'No implementation established by this inspection.'))+'</p>'+
     (example?'<div class="route18"><span>Register</span> → <span>Arch</span> → <span>Landing</span> → <span>Windlass</span></div>':'')+
     (c.refs.length?detail('Source evidence'+(c.source.observed&&!review?' from '+c.source.observed.slice(0,10):''),pre(c.refs.join('\n'))+pre(c.source)):'')+'</div>'
    const alerts=(conflict()?'<section class="warn18"><b>The project, scan or revision changed.</b>'+detail('Compare versions',pre({draft:base,current:c.source,latest:c.latest?.brief}))+btn('rebase18','Keep my edits against current evidence')+btn('reload18','Load latest saved draft')+'</section>':'')+
     p.conflicts.map(k=>'<div class="warn18">Your edit conflicts with the new suggestion for '+esc(labels[k])+pre(p.fields[k])+pre(p.suggested[k])+btn('keep_'+k,'Keep my edit')+btn('use_'+k,'Use new suggestion')+'</div>').join('')
    function procedure(){
     const t=c.starter
     return '<h3>'+esc(t.title)+'</h3><p>'+esc(t.support.manual)+'<br>'+esc(t.deliverable)+'</p><ol>'+p.steps.map(x=>'<li><label class="progress19"><input type="checkbox" data-progress="'+x.id+'" '+(x.reported?'checked':'')+'>'+esc(x.action)+'</label></li>').join('')+'</ol><h3>If it fails</h3><p>'+esc(t.commonFailure)+'. '+esc(t.recovery)+'</p><h3>Check the result</h3><p>'+esc(t.check)+'</p><p>Related systems include '+esc(t.related.join(', '))+'.</p>'+detail('Research scope and limitations',pre(t.research)+pre(t.support))+t.sources.map(([label,url])=>'<p><a target="_blank" rel="noopener noreferrer" href="'+esc(url)+'">'+esc(label)+'</a></p>').join('')
    }
    let side=(c.roles.length?'<h3>Current responsibilities</h3>'+c.roles.map(x=>'<p>'+esc(x)+'</p>').join(''):'')+
     (c.starter?'<h3>Next production step</h3><p id="nextAction19">'+esc(local&&p.work[d.step].kind==='Keep'?'Decide what happens if departure cannot be saved.':local?p.work[d.step].action:p.steps.find(s=>!s.reported)?.action||'Review the evidence before accepting this work.')+'</p>':'')+
     '<h3>Decisions</h3>'+qs.map((v,i)=>'<button class="jump18" id="step_'+i+'">'+esc(v.title)+'<span>'+esc(p.decisions[i]?.value||'Open')+' ›</span></button>').join('')+

     (review?detail('Reported checks and previous revisions',pre(c.history))+'<p>Player understanding remains open. Timing alone cannot establish it.</p>':'')+
     detail('Earlier choices',pre(d.history))+btn('craft18','Craft and integration')
    const nav='<div class="row controls18">'+(decide&&guided&&d.step&&(!example||scopeSteps.indexOf(q)>0)?btn('back18','Back'):'')+
     btn('next18',decide?(guided&&next&&!stopHere?'Next — '+esc(nextName):'Review brief'):'Edit decisions','primary')+
     btn('save18','Save for later')+detail('Export',btn('export18','Export draft'))+'</div>'
    let content=decide?(guided?intro(q)+panel(q,d.step):qs.map((v,i)=>intro(v)+panel(v,i)).join('')+(mode==='Detailed'?technical(p):'')):
     '<h2 tabindex="-1">Proposed assignment</h2>'+(p.unresolved.length?'<p>Only dependent work waits for clarification.</p>':'')+
     detail('Actions and checks',p.work.map(w=>'<h3>'+esc(w.scope)+'</h3><p>'+esc(w.action)+'</p><p>'+esc(w.check)+'</p>').join(''))+
     '<div class="row">'+btn('myself18','Work myself')+btn('handoff18','Prepare builder brief')+btn('pause18','Resume later')+'</div><div id="manual18"></div>'+
     (live&&p.operation?.guide?btn('location19','Preview guide installation'):'')+(group?btn('layout18','Review affected files')+(p.operation?btn('exportPlan18',p.operation.guide?'Download location guide':'Export operation manifest'):''):'')+
     (fresh?btn('setup18','Preview project setup'):'')+
     (live&&c.starter?btn('proposal18','Review system proposal'):'')+
     (review?detail('Changes since the previous brief',pre(c.priorHandoff?.brief||'No earlier prepared brief')+'<h3>Proposed revision</h3>'+pre(d.words)+pre(p.work[0].preserve)):'')+
     '<pre class="brief18">'+esc(p.brief)+'</pre>'+detail('How the answers contributed',pre(p.contributions))
    if(!$('#menu20')){
     $('.logo').insertAdjacentHTML('afterend','<button id="menu20" aria-expanded="false">Workspace</button>')
     $('#menu20').onclick=()=>$('#menu20').setAttribute('aria-expanded',String($('#menu20').getAttribute('aria-expanded')!=='true'))
    }
    $('#menu20').textContent=(games[game]?.name||'Workspace')+' menu'
    const w=p.work[d.step]
    const revision=review&&d.pin&&d.answers.decision?.choice==='evidence'?'<h3>Recording request</h3><p>'+esc(d.words.evidence||'Choose a view')+'</p><p>'+esc(w.preserve)+'</p>':''
    const menu='<div class="row tools20">'+memory+risk+(travel&&example?btn('scope20',local?'Game-wide travel':'Sample Level entrance'):'')+(guided&&decide?'<span>Step '+(scopeSteps.indexOf(q)+1)+' of '+scopeSteps.length+'</span>':'')+'</div>'
    const kept=w.kind==='Keep',last=d.returns?.at(-1)
    const resume=last?'<section class="result21"><b>Last work · '+esc(last.label)+'</b><p>'+esc(last.path)+'</p>'+(last.next?'<b>Resume here</b><p>'+esc(last.next)+'</p>':'')+detail('Work history',d.returns.map(x=>'<p>'+esc(x.label)+' · '+esc(x.path)+'<br>'+esc(x.next)+'</p>').join(''))+'</section>':''
    const action='<section class="now20"><h3>'+esc(kept?'Entry stays as it is':w.kind==='Capture'?'Request a view only':'Work on this now')+'</h3>'+
     (kept?btn('departure20','Next decision · If saving fails'):'<p id="nowText21">'+esc(w.action)+'</p>')+
     '<div class="row">'+(live&&p.operation?.guide?btn('location19','Review location guide'):'')+btn('myself18',kept?'Why keep this?':'Work myself')+btn('handoff18','Prepare a builder brief')+btn('pause18','Resume later')+'</div><div id="manual18"></div></section>'
    if(last)content=resume+content
    if(review&&decide&&d.pin)content=content.replace('<p id="moment19">','<p id="moment19">Pinned recording<br>')
    const context=detail('Goal and earlier decisions',info)
    const inheritance=local&&c.accepted?detail('Inherited requirement',pre(c.accepted.fields.requirements)):local&&d.answers.methods?.choices?.length?detail('Draft game-wide rules',pre(p.decisions.filter(x=>globalQ({id:x.question})).map(x=>x.value).join('\n'))):''
    if(review){
     const assignment='<div class="direction20"><p><b>Original request</b><br>'+esc(c.original)+'</p><p><b>Builder interpretation</b><br>'+esc(c.known.join(' ')||'None recorded.')+'</p></div>'
     const prev=c.handoff?.digest===c.latest?.digest&&p.brief===c.handoff?.brief?c.priorHandoff:c.handoff
     const changes=prev?Object.keys({...prev.draft.words,...d.words}).filter(k=>prev.draft.words[k]!==d.words[k]).map(k=>'<p>'+esc(prev.draft.words[k]||'No earlier note')+' → '+esc(d.words[k]||'Removed')+'</p>').join(''):''
     content=assignment+(changes?detail('Changed wording',changes):'')+(decide?'':revision)+content
    }
    box.innerHTML=titleBar+menu+'<div role="status" id="status18">'+esc(notice)+'</div>'+alerts+(review?'<div class="grid18 movie19"><div>'+media()+'<p>Watching a recording cannot erase progress.</p>'+(!clips.some((x,i)=>clips.some((y,j)=>i!==j&&x.entry===y.entry&&x.build!==y.build))?'<p>Earlier recording unavailable</p>':'') +detail('Source and instructions',pre(c.refs)+pre(c.source))+'</div><div>'+content+nav+(decide?action:'')+detail('Review history',side)+'</div></div>':'<div class="grid18"><div>'+(travel&&!local?detail('Current example',facts):facts)+inheritance+content+nav+(decide?action:'')+context+'</div><aside>'+side+'</aside></div>')
    box.classList.toggle('travel19',route==='Travel')
    if(el('material21'))el('material21').onchange=e=>{d.sampleType=e.target.value;remember();notice='Material changed in draft';paint().catch(error)}
    if(c.starter){
     const button=el('export18').closest('details')
     button.insertAdjacentHTML('afterend',btn('practice19','Show procedure')+'<div id="lesson19" hidden>'+procedure()+'</div>')
     function displaySteps(){
      el('lesson19').hidden=!d.showSteps
      el('practice19').textContent=d.showSteps?'Hide procedure':'Show procedure'
     }
     displaySteps()
     listen('practice19',()=>{d.showSteps=!d.showSteps;displaySteps();remember()})
    }
    if(!review&&decide&&guided){
     const goal=box.querySelector('.goal18')
     if(goal&&matchMedia('(max-width:820px)').matches){
      goal.outerHTML=detail('Current goal',goal.outerHTML)
     }
    }
    if(!solo&&!live&&game&&document.querySelector('#arcPreview'))document.querySelector('#arcPreview').title='Project preview'
    if(focus){const h=box.querySelector('h2[tabindex]');h?.focus({preventScroll:true});box.scrollIntoView({block:'start'})}
    function rerender(){notice='';remember();paint(true).catch(e=>fail(e.message))}
    box.querySelectorAll('[data-choice]').forEach(b=>b.onclick=()=>choose(qs.find(x=>x.id===b.dataset.id),b.dataset.choice))
    box.querySelectorAll('[data-q]').forEach(b=>b.onchange=()=>choose(qs.find(x=>x.id===b.dataset.q),b.value||'open'))
    box.oninput=e=>{
     const [kind,k]=e.target.id.split('_'),v=e.target.value
     if(e.target.dataset.progress){
      d.progress??={}
      d.progress[e.target.dataset.progress]=e.target.checked
      el('nextAction19').textContent=p.steps.find(s=>!d.progress[s.id])?.action||'Review the evidence before accepting this work.'
      notice='Progress marked in this draft. Verification remains separate.'
      remember();el('status18').textContent=notice
      if(d.part==='brief'){d.showSteps=true;paint().catch(e=>fail(e.message))}
      return
     }
     if(kind==='word'){
      d.words[k]=v
      if(k==='evidence'&&el('nowText21'))el('nowText21').textContent=v||'Choose the missing view.'
     }
     else if(['custom','reason','interpretation'].includes(kind)){
      answer(qs.find(x=>x.id===k))[kind]=v
      if(kind!=='reason'&&el('meaning_'+k))el('meaning_'+k).textContent='Interpretation stays open until you confirm it.'
     }
     else if(kind==='override')d.overrides[k]={value:v,base:d.overrides[k]?.base??p.suggested[k]}
     else return
     remember();el('status18').textContent='Unsaved edits'
    }
    qs.forEach(x=>listen('confirm_'+x.id,()=>{
     const a=answer(x)
     if(!a.custom?.trim()||!a.interpretation?.trim())return fail('Include both the original wording and what should happen.')
     a.confirmedText=a.custom;a.confirmedMeaning=a.interpretation;rerender()
    }))
    for(const k in labels){
     for(const prefix of ['reset_','use_'])listen(prefix+k,()=>{delete d.overrides[k];rerender()})
     listen('keep_'+k,()=>{d.overrides[k].base=p.suggested[k];rerender()})
    }
    const jumpScope=id=>{d.step=qs.findIndex(v=>v.id===id);d.part='decide';rerender()}
    listen('departure20',()=>jumpScope('departure'))
    listen('scope20',()=>jumpScope(local?'methods':'entry'))
    listen('rules20',()=>jumpScope('methods'))
    listen('local20',()=>{d.scopeTarget='local';rerender()})
    box.querySelectorAll('[data-aspect]').forEach(b=>b.onclick=()=>{d.words.focus=b.dataset.aspect;delete d.words.other;remember();paint().catch(e=>fail(e.message))})
    listen('exit18',back)
    if(!canSave){
     el('save18').textContent='Save in this tab'
     el('save18').title='Retained through refresh in this tab only. Choose projects in setup to keep revisions in Memory.'
    }
    if(solo)el('mode18').onchange=e=>{mode=e.target.value;routeState({depth:mode});rerender()}
    qs.forEach((x,i)=>listen('step_'+i,()=>{d.part='decide';d.step=i;rerender()}))
    listen('next18',()=>{d.showSteps=false;if(!decide)d.part='decide';else if(guided&&next&&!stopHere)d.step++;else d.part='brief';rerender()})
    listen('back18',()=>{d.step--;rerender()})
    listen('craft18',()=>guide())
    if(!solo)el('exit18').title='Browse all systems'
    listen('rebase18',()=>{base=c.source;previous=c.latest?.revision||0;notice='Review your answers against the changed evidence.';rerender()})
    listen('reload18',()=>{sessionStorage.removeItem(storage);location.reload()})
    listen('export18',async()=>{const v=await call('production_preview',{draft:d});download('production-draft.json',JSON.stringify({scope:c.scope,source:base,draft:d,...v},null,2))})
    listen('exportPlan18',()=>download(p.operation.guide?'locations.md':'manifest.json',p.operation.guide?p.operation.guide.map(x=>'- '+x+'  '+c.scope[1]+'/'+x).join('\n'):JSON.stringify(p.operation,null,2)))
    listen('location19',async()=>{
     let v=await call('location_preview')
     dialog('<h2>Review the location guide</h2><section id="document21"></section>'+detail('Edit wording',field('editGuide20','Guide',v.after,true)+btn('diff20','Refresh preview'))+detail('Show exact differences','<pre id="diffText20"></pre>')+'<p id="dirty21" role="status"></p><div class="row sticky21">'+btn('cancel21','Cancel')+btn('install19','Save and verify guide','primary')+(v.restore?btn('restore19','Restore previous state'):'')+'</div>')
     const edit=$('#editGuide20')
     const show=()=>{
      const dirty=edit.value!==v.after
      const links=new Map(v.links.map(n=>['- ['+n.split(/[\\/]/).pop()+'](<'+n+'>)',n]))
      const doc=v.after.split('\n').map(x=>links.has(x)?'<details><summary>'+esc(links.get(x).split(/[\\/]/).pop())+' · verified</summary><code>'+esc(links.get(x))+'</code></details>':x.startsWith('# ')?'<h3>'+esc(x.slice(2))+'</h3>':x?'<p>'+esc(x)+'</p>':'').join('')
      $('#document21').innerHTML='<b>'+(v.before===null?'Create':v.changed?'Update':'No changes to')+' Studio Locations.md</b><p>'+esc(v.path)+'</p><p>'+links.size+' source links checked. No project files move. Only this guide is backed up.</p><p>'+(v.changed?(v.before===null?'After creation, restore removes the new guide.':'After this edit, restore returns the previous wording.'):'The saved guide already matches.')+' Outside edits are protected.</p><section class="sheet21">'+doc+'</section>'
      $('#diffText20').textContent=v.diff
      $('#dirty21').textContent=dirty?'Wording changed. Refresh the preview before saving.':''
      $('#install19').disabled=!v.changed||dirty
      if($('#restore19'))$('#restore19').disabled=dirty
     }
     show();edit.oninput=show;on('cancel21',()=>modal.close())
     on('diff20',async()=>{v=await call('location_preview',{text:edit.value});show()})
     for(const restore of [false,true])on(restore?'restore19':'install19',async()=>{
      if(restore&&!confirm(v.backup==null?'Remove the last created guide?':'Return to the last backed-up wording?'))return
      const result=await call(restore?'location_restore':'location_apply',{text:v.after,confirmed:true,token:restore?v.restore:v.token})
      modal.close();notice='Verified in ledger entry '+result.entry;await paint()
     })
    })
    listen('layout18',()=>{layout={key:game,index:['keep','group','split'].indexOf(d.answers.layout?.choice),folder:d.answers.destination?.choice||'Gameplay'};if(layout.index<0||!p.operation)layout=null;return Architecture.open(game,'Improvements')})
    listen('setup18',()=>wizard('new',{idea:d.words.idea||'',experience:p.brief,endpoint:p.decisions[0].value,milestone:p.decisions[1].value,check:p.decisions[2].value,platform:p.decisions[3].value,engine:['web','unreal','custom'].includes(d.answers.tool?.choice)?d.answers.tool.choice:'',tools:d.words.tools||''}))
    listen('myself18',async()=>{
     const current=(await call('production_preview',{draft:d})).work[d.step]
     if(el('nowText21'))el('nowText21').textContent=current.action
     const method=c.starter?.method,assets=c.projectData.assets||[]
     const pathRows=assets.map((x,i)=>'<div class="path21"><b>'+esc(x.role)+'</b><code>'+esc(x.path)+'</code>'+btn('reveal21_'+i,'Show in folder')+(x.role==='Possible master'?btn('master21_'+i,x.path===d.master?'Selected candidate':'Use as candidate'):'')+'</div>').join('')
     const lines=kept?[['Preserved behavior',current.current],['Existing route evidence',current.check]]:[
      ['Start with',local?current.tools:fresh?(d.words.source||d.words.references||'Your sketch or a blank sheet'):(method?.material||current.tools)],
      ...(method&&!local?[['If you have existing work','Find the current '+method.material.toLowerCase()+' and preserve a copy before editing.'],['Make one example',method.make],['Connect it to play',method.connect]]:[]),
      ['Destination',current.consumer],['Keep intact',current.preserve],['Return for review',current.check]]
     el('manual18').innerHTML='<h3>'+esc(kept?'No rewrite assigned':fresh&&d.sampleType==='piece'?'Make a three-state piece sheet':method?.output||'Your working instructions')+'</h3>'+
      (fresh&&d.sampleType==='piece'?'<ol class="states21"><li><b>Idle</b>Place the piece at its intended board size.</li><li><b>Selected</b>Show which piece responds to a tap.</li><li><b>Cleared</b>Show what remains after a valid match.</li></ol>':'')+
      (pathRows?'<p>Inspect the export procedure before selecting a scene. Selecting a candidate does not authorize reimport.</p>'+pathRows:'')+
      lines.map(([k,v])=>'<p><b>'+k+'</b><br>'+esc(v)+'</p>').join('')+
      detail('Show file locations',pre([c.scope[1],...current.source].join('\n'))+'<p>Use your existing tools. No editor starts automatically.</p>')+
      (kept?'':'<div class="row">'+btn('copy21','Copy steps')+btn('return21','Record work & next step','primary')+'</div>')
     assets.forEach((x,i)=>{
      listen('master21_'+i,()=>{d.master=x.path;remember();notice='Candidate selected. Save the draft to retain it.';return paint()})
      listen('reveal21_'+i,()=>api('revealSource21',{project:game,route,path:x.path}))
     })
     listen('copy21',async()=>{const text=[current.action,...lines.map(([k,v])=>k+' · '+v),...current.source].join('\n');try{await navigator.clipboard.writeText(text);toast('Steps copied')}catch{dialog('<h2>Copy these steps</h2>'+pre(text))}})
     listen('return21',()=>{
      dialog('<h2>Bring work back</h2><p>Link the result by location. Studio records your description and path only. No file is uploaded or approved.</p>'+field('result21','What did you make?')+field('path21','File or reference (optional)')+btn('pick21','Choose a local file')+field('next21','Where should you pick up?', '',true)+btn('keep21',canSave?'Save with draft':'Keep in this tab','primary'))
      on('pick21',async()=>{const path=await api('pick',{folder:false});if(path)$('#path21').value=path})
      on('keep21',async()=>{
       if(!val('result21').trim())throw Error('Describe the work first.')
       ;(d.returns??=[]).push({label:val('result21').trim(),path:val('path21'),next:val('next21'),when:new Date().toISOString(),question:q.id})
       modal.close();await save('pause')
      })
     })
     el('manual18').scrollIntoView({block:'start'})
    })
    listen('proposal18',()=>{
     if(p.unresolved.length||p.conflicts.length||conflict())return fail('Resolve dependent questions and conflicts before adopting a complete specification.')
     dialog('<h2>Review requirements</h2>'+pre(p.fields)+btn('record18','Save proposal')+btn('approve18','Approve these requirements'))
     for(const approve of [false,true])on(approve?'approve18':'record18',async()=>{
      await api('frontier',{project:game,action:'architecture_record',options:{revision:c.source.revision,system:route,fields:p.fields,approve,direction:Object.fromEntries(p.decisions.map(x=>[x.question,x.value]))}})
      modal.close();c=await get();base=c.source;rerender()
     })
    })

    async function save(event){
     if(busy)return
     remember()
     if(!canSave){notice='Preview retained in this tab. Confirm the project in setup to save to Memory.';return paint()}
     if(conflict())return fail('Compare changes before saving.')
     busy=true
     try{
      const frozen=JSON.stringify(d),snapshot=JSON.parse(frozen)
      const v=await call('production_preview',{draft:snapshot})
      if(event==='handoff'&&v.brief!==p.brief)throw Error('Review the updated handoff first.')
      const result=await call('production_save',{id:c.id,source:base,previous,event,brief:v.brief,draft:snapshot})
      c=await get()
      if(c.latest?.revision!==result.revision||c.latest.brief!==v.brief||c.latest.digest!==result.digest)throw Error('Readback differs. Compare the current revision.')
      previous=result.revision
      notice='Revision '+result.revision+'  '+(JSON.stringify(d)!==frozen?'New edits are still unsaved.':event==='handoff'?'Brief available to your builder. Acknowledgment pending.':'Saved and verified. Resume at '+(d.returns?.at(-1)?.next||q.title))
      remember();await paint()
     }catch(e){
      try{c=await get();await paint()}catch{}
      fail(e.message+' Your draft is still available. Retry or export.')
     }finally{busy=false}
    }
    listen('save18',()=>save('pause'));listen('pause18',()=>save('pause'))
    listen('handoff18',async()=>{
     p.brief=(await call('production_preview',{draft:d})).brief
     el('manual18').innerHTML='<h3>Exact handoff preview</h3>'+pre(p.brief)+(canSave?btn('send18','Save handoff for builder'):'<p>Confirm the project before saving a handoff.</p>')
     listen('send18',()=>save('handoff'))
    })
    if(review){
     attachReview()
     if(!d.pin&&decide&&guided){
      const decision=box.querySelector('.decision18')
      if(decision&&!d.answers.decision?.choice){
       const wrap=document.createElement('details')
       wrap.innerHTML='<summary>Give feedback without a pin</summary>'
       decision.before(wrap);wrap.append(decision)
      }
     }
    }
   }
   if(review)clips=await api('reviewMedia',{project:game,route})
   await paint()
  }catch(e){box.textContent=e.message}
 }
 return {open,mount,takeLayout}
})()
