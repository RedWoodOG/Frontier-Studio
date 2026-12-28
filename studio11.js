let reviewRegion='',resumeMode=''
const modes=['Guided','Working','Detailed']
function routeState(changes){
 const url=new URL(location.href)
 for(const [k,v] of Object.entries(changes))if(v)url.searchParams.set(k,v);else url.searchParams.delete(k)
 history.replaceState(null,'',url.pathname+url.search)
}
async function restorePanel(){
 if(query.get('panel')==='memory'&&front.complete&&project)await memoryPanel()
 if(query.get('panel')==='craft')await Craft.open(page==='review'?task:0)
 if(query.get('panel')==='setup')settings()
 query.delete('panel')
}
modal.addEventListener('close',()=>{if(!modal.open){modal.classList.remove('walk','journal');routeState({scope:null,panel:null,filter:null,search:null,study:null,section:null,discipline:null})}})
function actionRow(id,title,text=''){
 return '<button class="pickRow" id="'+id+'"><span><b>'+esc(title)+'</b>'+(text?'<small>'+esc(text)+'</small>':'')+'</span><i aria-hidden="true">›</i></button>'
}
async function testLocal(){
 const el=$('#connectionResult')
 el.textContent='Testing the local connection…'
 try{const check=await api('connectionTest');el.textContent=check.ok?'Frontier answered on this PC. Your chat still needs its own connection.':'No response.'}
 catch(e){el.textContent='Frontier could not reach the local server. '+e.message}
}
function settings(next='home',initial=0){
 const draft={name:profile.name||'',style:front.level||'Guided',preferences:profile.preferences||'',share:!!profile.share,client:front.connection.client||'Independent',route:front.connection.route||'Local',games:{...profile.games}}
 const steps=['Your helper','Your preferences','Your games','Review setup']
 const collect=()=>{
  for(const [key,id] of Object.entries({client:'client',route:'route',name:'person',style:'style',preferences:'prefs'}))if($('#'+id))draft[key]=val(id)
  if($('#share'))draft.share=$('#share').checked
  if($('#gamesChoice'))draft.games=Object.fromEntries(all('[name=game]:checked').map(e=>[e.value,games[e.value].root]))
 }
 function walk(i){
  modal.classList.add('walk')
  routeState({panel:'setup'})
  const stepContent=[
   '<h2>How would you like to work?</h2><p>With a helper, you can describe a problem in your own words. Your agent can read earlier attempts, inspect the game with its tools and bring back a revision for you to review.</p><p>On your own, you can organize files, run setup checks, read the guide and record decisions. Frontier saves that history locally. It cannot investigate or build a revision by itself.</p>'+connectionHTML()+'<div class="row gap">'+btn('testLocal','Test local connection')+btn('syncSetup','Check for agent setup')+'</div><p role="status" id="connectionResult"></p>',
   '<h2>How much help would you like?</h2>'+field('person','Your name (optional)',draft.name)+'<label>Default view<select id="style">'+opts(modes,draft.style)+'</select></label><p id="styleExplanation"></p>'+field('prefs','What should your helper remember about how you work?',draft.preferences,true)+'<label class="check"><input type="checkbox" id="share" '+(draft.share?'checked':'')+'>Include my name and preferences in task briefs</label>',
   '<h2>Which games belong here?</h2><p>Check each folder before selecting it. This saves your list without scanning or changing any files.</p><div id="gamesChoice">'+choices()+'</div><p>You can leave this empty to start a new game.</p>',
   '<h2>Review your workspace</h2><dl><dt>Helper</dt><dd>'+esc(draft.client==='Independent'?'Independent work':draft.client+' using '+draft.route)+'</dd><dt>Default view</dt><dd>'+esc(draft.style)+'</dd><dt>Personal details in briefs</dt><dd>'+(draft.share?'Included':'Private')+'</dd></dl><h3>Games</h3>'+(Object.entries(draft.games).map(([id,path])=>'<p>'+esc(games[id]?.name)+'<code>'+esc(path)+'</code></p>').join('')||'<p>Start with an empty workspace.</p>')+'<p>Each game keeps its own decisions, attempts and baselines. Selecting a helper does not grant permission to edit a game.</p>'
  ]
  dialog('<div class="steps">'+steps.map((s,n)=>'<span '+(i===n?'aria-current="step"':'')+'>'+s+'</span>').join('')+'</div>'+stepContent[i]+'<div class="walkFoot">'+(i?btn('backStep','Back'):'')+btn(i===3?'saveSetup':'nextSetup',i===3?'Save workspace':'Continue','primary')+'</div>')
  modal.scrollTop=0
  if(!i){
   $('#client').value=draft.client;$('#route').value=draft.route;connectionEvents()
   on('testLocal',testLocal)
   on('syncSetup',async()=>{await loadWorkspace();if(!front.complete)throw Error('No setup has been saved yet.');modal.close();await chooseRoute(next)})
   testLocal()
  }
  if(i===1){const hint=()=>$('#styleExplanation').textContent=({Guided:'Explain the next choice with an example.',Working:'Show related actions together.',Detailed:'Open the evidence and technical details.'})[val('style')];$('#style').onchange=hint;hint()}
  if(i===2)all('[name=game]').forEach(e=>e.checked=draft.games[e.value]===games[e.value].root)
  on('nextSetup',()=>{collect();walk(i+1)})
  on('backStep',()=>{collect();walk(i-1)})
  on('saveSetup',async()=>{await fx('configure',{...draft,confirmed:true});modal.close();await loadWorkspace();await chooseRoute(next);if(active.length&&next==='home')toast('Open Project architecture to inspect source or plan a system.')})
 }
 walk(initial)
}
async function home(){
 await loadWorkspace();setDepth()
 const g=games[project],t=g?.tasks[0]
 $('#memory').hidden=!g||!front.complete
 if(!front.complete){
  view.innerHTML='<div class="welcome11"><section><h1>Set up Frontier</h1><p>Choose a helper, tell Frontier how you like to work and confirm which games belong here.</p>'+btn('personal','Start setup','primary')+' '+btn('refresh','Check for agent setup')+'</section><section><h2>Before you start</h2>'+actionRow('idea17','Start with an idea','Work back from what the player will achieve.')+actionRow('seeArchitecture','Project architecture','Explore saved reports and plan systems.')+(Object.values(games).some(g=>g.scan)?actionRow('seeNotes','Preview directory notes','See what to keep and what needs checking before choosing a project.'):'')+actionRow('guide','Explore the production guide','Use the craft examples without connecting an agent.')+actionRow('seeMemory','How project memory works','See what Frontier saves and what your helper can read.')+'</section></div>'
  on('idea17',()=>Guided.open('new'));on('seeArchitecture',()=>Architecture.choose());on('seeNotes',()=>previewNotes());on('personal',()=>settings());on('refresh',home);on('guide',guide)
  on('seeMemory',()=>dialog('<h2>Project memory</h2><p>Each game keeps its own decisions, tests and feedback on this PC. A helper can read the history and report what worked or failed. You decide which successful version to use for future comparisons.</p><p>Frontier can only remember work saved here. Conversations in other apps stay there unless you or your helper bring them in.</p>'+btn('firstSetup','Start setup','primary')))
  on('firstSetup',()=>settings())
  return
 }
 const pending=g?(await fx('production_index')).jobs[0]:null
 const idea21=(await api('frontier',{action:'production_context',project:'',options:{route:'new'}})).latest
 let a=g?await api('art'):null
 if(page!=='home'||project!==g?.id&&g)return
 const shot=a?.video?'<video controls muted preload="metadata" poster="'+a.poster+'?'+token+'" src="'+a.video+'?'+token+'"></video>':a?.image?'<img alt="Saved gameplay screenshot" src="'+a.image+'?'+token+'">':''
 const paths=(pending?actionRow('resume21','Resume '+pending.route+' · r'+pending.revision,pending.next||pending.result||'Reopen the saved production step'):'')+(idea21?actionRow('ideaDraft21','Resume your concept',idea21.draft.words?.idea||'Open the last concept draft'):'')+(g?actionRow('architecture','Project architecture','Check progress risks, responsibilities and decisions.')+actionRow('directory','Directory notes',directoryLead(g.scan)): '')+actionRow('idea','Start a game','Turn an idea into a first playable goal.')+actionRow('bring','Bring in a game','Check the working copy before changing files.')+(g?actionRow('recover','Get unstuck','Find the last working version and what changed.'):'')+actionRow('guide','Explore the guide','Learn a technique or diagnose a problem.')
 view.innerHTML='<div class="row between welcomeHead"><h1>'+(profile.name?'Welcome back, '+esc(profile.name):'What are we working on?')+'</h1>'+btn('settings','Manage projects')+'</div>'+resumeDraft()+'<div class="homeGrid"><div>'+(g?'<section class="feature">'+(shot?'<div id="art">'+shot+'</div>':'')+'<div class="row between featureFoot"><div><h2>'+esc(g.name)+'</h2><p>'+esc(t?.id===66&&project==='frontier'?'Wheel repair. '+(t.state==='presented capture ready for review'?'Ready for review.':t.state):t?.intent||g.milestone)+'</p></div>'+btn('resume',t?(t.id===66&&project==='frontier'?'Review footage':'Open task'):'Open setup','primary')+'</div></section><div class="row homeLinks">'+btn('map','Project setup')+btn('todo','Open work list')+btn('plugins','Engine plugins')+'</div>':'<section class="feature pad"><h2>Start your project</h2><p>Choose a game from the registered folders or bring in another project.</p>'+btn('pickGames','Choose games','primary')+'</section>')+'</div><section><h2>'+(g?'How can I help?':'Get started')+'</h2>'+paths+'</section></div><div class="row foot">'+btn('assistantSetup','Helper and preferences')+btn('library','Project library')+btn('refresh','Refresh activity')+'</div>'
 wireOffice();on('guide',guide);on('resume21',()=>Guided.open(pending.route,g.id));on('ideaDraft21',()=>Guided.open('new'));on('idea',()=>wizard('new'));on('bring',()=>wizard('adopt'));on('recover',recovery)
 on('settings',()=>settings('home',2));on('pickGames',()=>settings('home',2));on('assistantSetup',()=>settings());on('refresh',home)
 on('library',libraryHome);if(!t&&$('#map'))$('#map').remove();on('map',()=>navigate('setup'));on('todo',()=>navigate('work'));on('plugins',plugins)
 on('resume',()=>openGame(project,t?'review':'setup',t?.id));on('architecture',()=>Architecture.open(project));on('directory',()=>openGame(project,'health'))
}
function designGuide(){
 const wheel=project==='frontier'&&games[project].tasks.some(t=>t.id===66)
 if(!wheel)return
 view.insertAdjacentHTML('afterbegin','<section id="water"></section>')
 const options=[['I can see water, but I lose track of it.','Follow the route from the outlet to the basin.','Examine the water route',19],['The water blends into the stone.','Check contrast and how wet surfaces catch the light.','Examine wet surfaces',12],['The message appears too soon.','Compare the arrival of water with the message.','Review the sequence',22],['I’m not sure what feels wrong.','Check the action one step at a time.','Investigate the problem',0]]
 function show(){
  let selected=Math.min(3,Math.max(0,Number(new URLSearchParams(location.search).get('issue'))||0))
  const el=$('#water')
  el.innerHTML='<div class="row between"><h1>Why is the repair hard to follow?</h1>'+btn('closeHelp','View design history')+'</div><p>Watch the first few seconds without reading the message. Where does the water go?</p><div class="two waterGrid"><div id="watch"></div><div><h2>Choose the closest description</h2>'+options.map((o,i)=>actionRow('cause'+i,o[0],o[1])).join('')+btn('examine',options[selected][2],'primary')+'</div></div>'
  const select=i=>{selected=i;routeState({issue:String(i),guide:'water'});options.forEach((o,j)=>$('#cause'+j).setAttribute('aria-pressed',i===j));$('#examine').textContent=options[i][2]}
  options.forEach((o,i)=>on('cause'+i,()=>select(i)));select(selected)
  on('examine',async()=>{if(selected===2){resumeMode='sequence';return openGame('frontier','review',66)}await Craft.open(66,options[selected][3])})
  on('closeHelp',()=>{routeState({guide:'history',issue:null});el.innerHTML=btn('openWater','Review the wheel repair');on('openWater',show)})
  const watch=$('#watch');api('art').then(a=>{watch.innerHTML=a.video?'<video controls preload="metadata" poster="'+a.poster+'?'+token+'" src="'+a.video+'?'+token+'"></video>':'<p>The saved clip is unavailable.</p>'}).catch(error)
 }
 const q=new URLSearchParams(location.search)
 if(q.get('guide')==='water'||(level()==='Guided'&&q.get('guide')!=='history'))show()
 else{$('#water').innerHTML=btn('openWater','Review the wheel repair');on('openWater',show)}
}

async function memoryPanel(){
 if(!project||!front.complete)return settings('home')
 const key=project,h=await fx('memory'),index19=await fx('production_index'),jobs=index19.jobs,briefs=(await fx('brief_history')).snapshots.reverse()
 if(key!==project)return
 const q=new URLSearchParams(location.search)
 const scopes='<option value="">Entire project</option>'+Object.entries(h.titles).map(([id,title])=>selectOption(id,title,q.get('scope')||(page==='review'?String(task):''))).join('')
 const filterOpts=['All records','Baselines','Decision','Needs work','Failed','Worked','Accepted','Lesson','Delivered','Interrupted']
 modal.classList.add('journal')
 dialog('<h2>'+esc(projects[project])+' memory</h2>'+index19.accepted.map(v=>detail('Approved requirement • '+esc(v.system)+' #'+v.entry,pre(v.text))).join('')+jobs.map((v,i)=>actionRow('job'+i,v.route,({draft:'Draft',pause:'Saved draft',handoff:'Prepared for builder, awaiting acknowledgment',acknowledged:'Builder acknowledged'})[v.event]+' • revision '+v.revision)).join('')+(briefs.length?detail('Earlier production briefs',briefs.map((v,i)=>detail(esc(v.title)+' draft '+v.id,pre(v.brief)+btn('reopen17'+i,'Open current draft'))).join('')):'')+'<p>Each attempt is counted once per outcome. A successful test and your acceptance are recorded separately.</p><div class="memoryFilters"><label>Scope<select id="memScope">'+scopes+'</select></label><label>Show<select id="memFilter">'+opts(filterOpts,q.get('filter'))+'</select></label>'+field('memSearch','Find in records',q.get('search')||'')+'</div><div class="row between"><p id="counts"></p>'+btn('newObservation','Record outcome','primary')+'</div><div id="historyList"></div>')
 jobs.forEach((v,i)=>on('job'+i,()=>{modal.close();return Guided.open(v.route,key)}))
 briefs.forEach((v,i)=>on('reopen17'+i,()=>{modal.close();return Guided.open(v.route,key)}))
 let cap=6
 function renderRows(){
  const scope=+val('memScope'),filter=val('memFilter'),search=val('memSearch').trim().toLowerCase()
  routeState({panel:'memory',filter,scope:scope?String(scope):'0',search})
  const counts=h.counts.filter(c=>!scope||c.task===scope)
  $('#counts').textContent=counts.length?['issues','failures','wins','accepted'].map((k,i)=>counts.reduce((a,c)=>a+c[k],0)+' '+['needing revision','failed','reported working','accepted'][i]).join(', '):'No outcomes recorded yet.'
  const matches=h.rows.filter(r=>(!scope||r.task===scope)&&(filter==='All records'||(filter==='Baselines'?r.baseline:r.kind===filter))&&[r.title,r.text,r.attempt,r.next,r.evidence].join(' ').toLowerCase().includes(search))
  const displayed=matches.slice(0,cap)
  $('#historyList').innerHTML=displayed.map(r=>'<details class="memoryRow"><summary><span>'+esc(r.baseline?'Chosen baseline':r.kind)+'</span><b>'+esc(r.title.slice(0,105))+'</b><small>'+esc(r.attempt||r.when.slice(0,10))+'</small></summary><div class="recordDetail"><p class="words">'+esc(r.text)+'</p>'+(r.evidence?'<p>Evidence: '+esc(r.evidence)+'</p>':'')+(r.next?'<p>Next: '+esc(r.next)+'</p>':'')+'<small>'+esc(r.by)+' recorded this on '+esc(r.when)+' UTC. Entry #'+r.id+'</small><div class="row">'+(r.task?btn('visit'+r.id,'Open task'):'')+(['Worked','Accepted'].includes(r.kind)?btn('pin'+r.id,r.baseline?'Clear baseline':'Choose as baseline'):'')+'</div></div></details>').join('')+(matches.length>cap?btn('more','Show more'):'')+(!matches.length?'<p>No matching records.</p>':'')
  on('more',()=>{cap+=6;renderRows()})
  displayed.forEach(r=>{
   on('visit'+r.id,()=>{modal.close();return openGame(project,'review',r.task)})
   on('pin'+r.id,()=>{
    dialog('<h2>'+(r.baseline?'Clear this baseline?':'Use this result as the baseline?')+'</h2><p>'+esc(r.title)+'</p><p>'+esc(r.text)+'</p>'+field('whyBaseline','Why are you changing this comparison point?','',true)+btn('baselineConfirm','Save decision','primary')+' '+btn('cancelPin','Back'))
    on('cancelPin',memoryPanel);on('baselineConfirm',async()=>{await fx('baseline',{task:r.task,entry:r.baseline?null:r.id,reason:val('whyBaseline')});await memoryPanel()})
   })
  })
 }
 for(const id of ['memScope','memFilter','memSearch'])$('#'+id).oninput=()=>{cap=6;renderRows()}
 renderRows()
 on('newObservation',()=>{
  const scope=val('memScope')
  dialog('<h2>Record what happened</h2><div class="two"><label>Scope<select id="recordScope">'+scopes+'</select></label><label>Record type<select id="outcome">'+opts(['Decision','Needs work','Failed','Worked','Lesson'],'Decision')+'</select></label></div>'+field('subject','What were you trying to do?')+field('finding','What happened and why?','',true)+'<div id="attemptFields">'+field('attemptRef','Build or attempt ID')+field('proof','Evidence or test result')+'</div>'+field('nextAction','What should the next person try or preserve?')+'<div class="walkFoot">'+btn('returnMemory','Back')+btn('saveOutcome','Save record','primary')+'</div>')
  $('#recordScope').value=scope
  const update=()=>$('#attemptFields').hidden=['Lesson','Decision'].includes(val('outcome'))
  $('#outcome').onchange=update;update()
  on('returnMemory',memoryPanel)
  on('saveOutcome',async()=>{await fx('remember',{kind:val('outcome'),task:+val('recordScope')||null,title:val('subject'),text:val('finding'),attempt:$('#attemptFields').hidden?'':val('attemptRef'),evidence:$('#attemptFields').hidden?'':val('proof'),next:val('nextAction')});routeState({filter:null,search:null,scope:val('recordScope')||'0'});await memoryPanel()})
 })
}
on('memory',memoryPanel)
function focusReview({original,pass,plan,header,intent,stage,info,timeline,form,checks,wheel,rows}){
 const title=wheel?'Wheel repair':original.intent.slice(0,72)
 view.innerHTML='<div class="row between reviewHead"><h1>'+esc(title)+'</h1><div class="row">'+btn('compareMode','Compare')+btn('sequenceMode','Sequence')+'</div></div><div class="reviewLayout"><div class="feed">'+stage+'</div><aside class="feedbackBox"><h2>Your request</h2><p>'+esc(original.intent)+'</p>'+form+'</aside></div><div class="row toolsRow"></div>'+detail('Builder interpretation and checks', (plan?'<p>'+esc(plan.behavior)+' '+esc(plan.feedback)+'</p>':'')+info+checks)+detail('Review history',timeline)+detail('Builder brief',pre(data.brief))+detail('Files and evidence','<div id="assets"></div>')
 const tmp=document.createElement('div');tmp.innerHTML=header
 for(const id of ['tasks','start'])$('.toolsRow').appendChild(tmp.querySelector('#'+id))
 if($('#words')){
  const save=$('#save'),words=$('#words').parentNode
  save.textContent='Request changes';words.firstChild.textContent='Feedback on this revision'
  const formBox=$('.feedbackBox .card')
  const more=document.createElement('details');more.innerHTML='<summary>What to preserve or revisit</summary>'
  for(const id of ['keep','reject'])more.appendChild($('#'+id).parentNode)
  formBox.insertBefore(more,save)
  formBox.querySelector('h2').remove()
 }
}
function wireReview(){
 if($('#tasks').options.length<2)$('#tasks').hidden=true
 if($('#passes').options.length<2)$('#passes').hidden=true
}
function reviewMedia(left,right,wheel,normal){
 const stage=$('.reviewLayout .stage')
 if(!stage)return
 const box=$('.reviewLayout'),target=$('#target'),before=$('#compareMode'),sequence=$('#sequenceMode')
 let mode=resumeMode||new URLSearchParams(location.search).get('view')||'revision'
 resumeMode='';reviewRegion=''
 const isMovie=right?.tagName==='VIDEO';if(!right&&left)mode='original'
 before.hidden=!left||!right;sequence.hidden=!isMovie
 if(!['revision','sequence','compare','original'].includes(mode)||!isMovie&&mode==='sequence'||!left&&mode!=='revision')mode='revision'
 stage.querySelector('h2').innerHTML='<span id="viewName">Revision</span> '+(left&&right?btn('swap','Show original'):'')
 const bar=$('#media .bar')
 if(target&&right)bar.insertAdjacentHTML('beforeend',btn('drawRegion','Mark area'))
 function apply(){
  box.dataset.view=mode;routeState({view:mode,pass:$('#passes').value,camera:$('#which').value})
  $('#viewName').textContent=({revision:'Revision',compare:'Comparison',sequence:'Sequence',original:'Original'})[mode]||'Revision'
  before.textContent=mode==='compare'?'Show revision':'Compare'
  sequence.textContent=mode==='sequence'?'Show revision':'Sequence'
  if($('#swap')){$('#swap').textContent=mode==='original'?'Show revision':'Show original';$('#swap').hidden=mode==='compare'}
  if($('#drawRegion'))$('#drawRegion').hidden=mode==='original'
  if($('#pair'))$('#pair').hidden=mode!=='compare'||!isMovie
  for(let id of ['dry','flow','reveal'])if($('#'+id))$('#'+id).hidden=mode!=='sequence'
  if($('#which'))$('#which').hidden=$('#which').options.length<2
  if(mode==='sequence'&&!wheel&&!$('#scenePoints')){
    const points=document.createElement('div');points.id='scenePoints';points.className='row'
    for(const p of [0,.25,.5,.75,.95]){let b=document.createElement('button');b.textContent=p?'Jump to '+Math.round(p*100)+'%':'Start';b.onclick=()=>{if(isFinite(right.duration))right.currentTime=right.duration*p};points.appendChild(b)}
    bar.appendChild(points)
  }
  if($('#scenePoints'))$('#scenePoints').hidden=mode!=='sequence'
 }
 function change(to){
   if($('#markSurface'))$('#drawRegion').click()
   const video=mode==='original'?left:right
   for(let v of [left,right])if(v?.tagName==='VIDEO'){v.pause();if(video?.tagName==='VIDEO'&&v!==video&&isFinite(v.duration))v.currentTime=Math.min(v.duration,video.currentTime)}
   mode=mode===to?'revision':to;apply()
 }
 on('compareMode',()=>change('compare'));on('sequenceMode',()=>change('sequence'));on('swap',()=>change('original'))
 apply()
 if(!target||!right)return
 const surface=right.parentElement
 const reset=()=>{
  reviewRegion='';$('#reviewMark')?.remove();$('#markSurface')?.remove()
  if($('#drawRegion'))$('#drawRegion').textContent='Mark area'
  if($('#words'))$('#words').parentNode.firstChild.textContent='Feedback on this revision'
 }
 on('drawRegion',()=>{
  if($('#markSurface')){reset();return}
  if(isMovie){right.pause();$('#moment').value=right.currentTime.toFixed(2)+' s'}
  let pad=document.createElement('div');pad.id='markSurface';pad.innerHTML='<div hidden id="reviewMark"></div>'
  surface.style.position='relative';surface.appendChild(pad);pad.style.top=right.offsetTop+'px';pad.style.bottom='0'
  $('#drawRegion').textContent='Clear selection'
  const zone=$('#reviewMark')
  function pos(e){let b=pad.getBoundingClientRect();return [(e.clientX-b.left)/b.width,(e.clientY-b.top)/b.height].map(n=>Math.max(0,Math.min(1,n)))}
  let down
  pad.onpointerdown=e=>{e.preventDefault();pad.setPointerCapture(e.pointerId);down=pos(e)}
  pad.onpointermove=e=>{if(!down)return;const [x,y]=pos(e),rect=[Math.min(x,down[0]),Math.min(y,down[1]),Math.abs(x-down[0]),Math.abs(y-down[1])]
   zone.hidden=false;['left','top','width','height'].forEach((n,i)=>zone.style[n]=rect[i]*100+'%')
   reviewRegion='Marked area on '+($('#which').selectedOptions[0]?.textContent||'revision')+(isMovie?' at '+right.currentTime.toFixed(2)+' s':'')+' (left, top, width, height): '+rect.map(n=>(100*n).toFixed(2)+'%').join(', ')
   $('#words').parentNode.firstChild.textContent='Feedback on this area'}
  pad.onpointerup=pad.onpointercancel=()=>{down=null}
  if(isMovie)right.addEventListener('seeking',reset,{once:true})
 })
}
startStudio()

function recordText(text){
 try{
   const obj=JSON.parse(text)
   if(typeof obj==='string')return obj
   if(typeof obj!=='object'||!obj)return text
   return [obj.reason,obj.intent,obj.words,obj.finding,obj.next,obj.text].filter(x=>typeof x==='string').join('\n')||'Open the project record for the full details.'
 }catch{return text}
}
