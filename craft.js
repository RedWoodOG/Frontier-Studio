const Craft=(()=>{
 let lib,studies=[],taskId,model,issue='',area='',procedure,origin='',projectKey
 const pageTitle=(k,h)=>'<div class="craftLead"><h2>'+esc(h)+'</h2></div>'
 const pair=(a,b)=>'<div class="two">'+a+b+'</div>'
 const summary=(h,p)=>'<div class="craftItem"><b>'+esc(h)+'</b><p>'+esc(p)+'</p></div>'
 const choose=(id,label,options)=>'<label>'+esc(label)+'<select id="'+id+'">'+options+'</select></label>'
 const clip=s=>esc(s).replaceAll('\n','<br>')
 const picture=i=>'/craft-image/'+i+'?'+token
 function show(html,back){
   modal.classList.add('craft')
   dialog((back?btn('backCraft','Back'):'')+html)
   modal.scrollTop=0
   if(back)on('backCraft',back)
 }
 modal.addEventListener('close',()=>{if(!modal.open)modal.classList.remove('craft')})
 function button(el,t=0){
  el.insertAdjacentHTML('afterend',btn('craftLink','Craft & Construction'))
  on('craftLink',()=>open(t))
 }
 async function open(t=0,lesson=null){
  taskId=t;projectKey=project;issue=area='';model=null
  if(!lib)lib=await fx('craft_library')
  studies=project&&front.complete?await fx('craft_list'):[]
  routeState({panel:'craft'})
  if(lesson===0)return diagnose()
  if(lesson)return teach(lib.lessons[lesson-1],lobby)
  const url=new URLSearchParams(location.search)
  if(url.get('study')&&studies.some(s=>s.study===+url.get('study')))return study(+url.get('study'),['plan','evidence','compare','history','decision'].includes(url.get('section'))?url.get('section'):'plan')
  lobby()
 }
 const lessonList=()=>lib.lessons.filter(l=>!area||l.area===area)
 function lobby(){
  routeState({study:null,section:null})
  const linked=studies.filter(s=>!taskId||s.task===taskId)
  show(pageTitle('Production guide'+(taskId?' / Task #'+taskId:''),'Craft & Construction')+
    '<div class="craftBanner"><div><h3>Improve an existing asset</h3><p>Start with what feels wrong. Inspect one example before repeating a change.</p></div>'+btn('diagnose','Investigate a problem','primary')+'</div>'+
    (linked.length?'<h3>Continue a sample</h3>'+linked.map(s=>line('study'+s.study,s.sample,'Task #'+s.task+' · '+s.state)).join(''):'')+
    (taskId?btn('allStudies','All project samples'):'')+
    '<div class="craftSearch">'+field('craftQuery','Find a technique')+choose('discipline','Discipline',opts(['All disciplines',...new Set(lib.lessons.map(l=>l.discipline))],''))+'</div><div id="lessons"></div>')
  on('diagnose',diagnose);on('allStudies',()=>open())
  linked.forEach(s=>on('study'+s.study,()=>study(s.study)))
  const params=new URLSearchParams(location.search)
  $('#craftQuery').value=params.get('search')||''
  if(params.get('discipline'))$('#discipline').value=params.get('discipline')
  let shown=9
  function filter(){
    routeState({search:val('craftQuery'),discipline:val('discipline')})
    let list=lib.lessons.filter(l=>(val('discipline')==='All disciplines'||val('discipline')===l.discipline)&&Object.values(l).join(' ').toLowerCase().includes(val('craftQuery').toLowerCase()))
    $('#lessons').innerHTML=list.slice(0,shown).map(l=>'<button id="l'+l.id+'" class="lesson">'+drawing(l.diagram,true)+'<span><small>'+esc(l.discipline)+'</small><b>'+esc(l.title)+'</b></span></button>').join('')||'<p>No exact match. Try a material or a visible symptom.</p>'
    if(list.length>shown){$('#lessons').insertAdjacentHTML('beforeend',btn('moreLessons','Show more'));on('moreLessons',()=>{shown+=9;filter()})}
    list.forEach(l=>on('l'+l.id,()=>{area=l.area;issue='';teach(l,lobby)}))
  }
  $('#craftQuery').oninput=filter;$('#discipline').onchange=filter;filter()
 }
 function diagnose(){
  show(pageTitle('Improve an existing asset','What isn’t working?')+'<div class="two">'+lib.issues.map((s,i)=>btn('i'+i,s,'diagnosis')).join('')+'</div>',lobby)
  lib.issues.forEach((s,i)=>on('i'+i,()=>{issue=s;area=['construction','wear','thickness','proportions','shape','function','integration','surface','shape',''][i];areas()}))
 }
 function areas(){
  show(pageTitle(issue,'What would you like to examine?')+'<p>Start with the outline at player distance. Then check the joints, contact and surface separately. Change just one thing at a time.</p><div class="two">'+Object.entries(lib.areas).map(([key,question])=>'<button class="diagnosis" id="a'+key+'"><b>'+esc(key)+'</b>'+(area===key?' · Suggested':'')+'<small>'+esc(question)+'</small></button>').join('')+'</div>',diagnose)
  Object.keys(lib.areas).forEach(key=>on('a'+key,()=>{area=key;recommended()}))
 }
 function recommended(){
  const list=lessonList(),more={proportions:[15,16],attachment:[2,17],shape:[14,21,15],function:[7,23],integration:[13,14],surface:[14,2],wear:[5,24],weight:[9,17],construction:[2,8],thickness:[3,11]}[area]
  more.forEach(i=>{if(!list.includes(lib.lessons[i-1]))list.push(lib.lessons[i-1])})
  show(pageTitle(area,lib.areas[area])+list.map(l=>line('rec'+l.id,l.title,l.mistake)).join(''),areas)
  list.forEach(l=>on('rec'+l.id,()=>teach(l,recommended)))
 }
 function drawing(type,good){
  const [a,b]=({
   roof:['M10 65V30H89V65Z','M8 65V34L47 12L92 34V65ZM65 21V8H76V26M2 36L47 10L98 36M12 42H87'],
   arch:['M15 68V8H85V68M35 68V25H65V68','M9 68V8H90V68M25 68V38A24 24 0 0 1 73 38V68M33 68V38A16 16 0 0 1 65 38V68M33 38L25 38M49 22V14M65 38H73M36 31L28 26'],
   window:['M15 10H85V66H15ZM34 22H66V54H34Z','M15 10H85V66H15ZM29 18H71V56H29ZM37 25H63V49H37ZM29 18L37 25M71 18L63 25M71 56L63 49M29 56L37 49M24 58H77'],
   slope:['M4 50H96M19 25V36M49 25V36M79 25V36','M4 28L78 58H96M11 16L63 37L50 38M63 37L56 28M76 57V67H90V57M79 46V61M86 46V61'],
   weave:['M20 12V66M40 12V66M60 12V66M80 12V66M6 25H94M6 45H94','M20 12V20M20 30V66M40 12V40M40 50V66M60 12V20M60 30V66M80 12V40M80 50V66M6 25H35M45 25H75M85 25H94M6 45H15M25 45H55M65 45H94'],
   wheel:['M5 67H95M50 5a24 24 0 1 0 .01 0M45 23h10v10H45Z','M5 67H95M50 9a29 29 0 1 0 .01 0M21 38H79M50 9V67M30 18L70 58M70 18L30 58M47 35H53V41H47Z'],
   strap:['M20 9L28 68H72L80 9ZM6 22H94V31H6Z','M20 9L28 68H72L80 9ZM20 20H80L78 29H22ZM24 50H76L75 58H25ZM46 20V29H54V20'],
   cloth:['M10 65V12M90 65V12M24 26H76','M10 65V12M90 65V12M10 16Q50 55 90 16M10 20Q50 65 90 20M5 16H15M85 16H95'],
   pile:['M6 66H94M30 34a10 10 0 1 0 .1 0M70 34a10 10 0 1 0 .1 0M50 5a10 10 0 1 0 .1 0','M6 66H94M38 42a12 12 0 1 0 .1 0M62 42a12 12 0 1 0 .1 0M50 21a12 12 0 1 0 .1 0'],
   edge:['M9 60V14H92','M9 60V25L20 14H92M9 25H20V14M20 25L47 51M9 25L36 51M20 14L47 40'],
   tree:['M48 69V10M52 69V10M22 23H78M22 40H78','M40 69L47 46L23 22L45 36L49 5L54 38L85 14L55 48L60 69M67 27L66 10M36 30L33 12'],
   light:['M5 10H95M5 35H95M5 60H95','M12 9L36 24L22 32ZM32 34L14 63H92L47 27M44 63V44H64V63M75 63H94'],
   pulse:['M7 25H94M7 52H94M15 18V33M15 44V60','M7 25H29L34 7L41 25H94M7 52H57L62 34L69 52H94M34 33H54L48 28'],
   tiles:['M10 12H90V65H10ZM10 38H90M36 12V65M63 12V65','M10 12H90V65H10ZM10 38H90M36 12V65M63 12V65M6 8H67V42H40V69H6ZM18 24L23 29L30 18']
  })[type]
  return '<svg class="diagram" aria-hidden="true" viewBox="0 0 100 76"><path stroke="'+(good?'#ffc078':'#abaeb7')+'" stroke-linejoin="round" stroke-linecap="round" stroke-width="2" fill="none" d="'+(good?b:a)+'"/></svg>'
 }
 function teach(l,back){
  procedure=l
  const instruction=summary('Try it yourself',l.steps)+summary('Check in context',l.check)
  const tech=summary('Tools',l.tools)+'<p>Frontier procedure · <a target="_blank" rel="noreferrer" href="'+esc(l.url)+'">Technical reference ↗</a></p>'+summary('Evidence limits','A picture can suggest a fault. Check dimensions, topology, collision, rigging and performance in the source or running game.')
  const history=studies.filter(s=>s.lesson===l.id)
  show(pageTitle(l.discipline+' / '+level(),l.title)+pair('<div class="lessonBody"><h3>'+esc(l.outcome)+'</h3><p>'+esc(l.ask)+'</p>'+summary('Watch for',l.mistake)+summary('In plain language',l.term)+'</div>','<div class="example">'+pair('<figure>'+drawing(l.diagram,false)+'<figcaption>Inspect</figcaption></figure>','<figure>'+drawing(l.diagram,true)+'<figcaption>Try</figcaption></figure>')+'<small>Concept diagram · '+esc(l.area)+'</small></div>')+(level()==='Guided'?detail('Show me how to correct it',instruction):instruction)+(level()==='Detailed'?tech:detail('Tools, evidence and research',tech))+'<div class="row space">'+btn('useLesson',project&&front.complete?'Start one sample':'Set up a project to save work','primary')+btn('otherLessons','All procedures')+'</div>'+history.map(s=>line('hist'+s.study,s.sample,s.state)).join(''),back)
  on('otherLessons',lobby);on('useLesson',()=>{if(!project||!front.complete){modal.close();return settings('design')}begin(()=>teach(l,back))})
  history.forEach(s=>on('hist'+s.study,()=>study(s.study)))
 }
 function begin(back){
  const g=games[project],original=g.tasks.find(t=>t.id===taskId),wheel=project==='frontier'&&taskId===66
  show(pageTitle(g.name+' / '+procedure.title,'Define one representative sample')+
    (original?summary('Original task #'+taskId,original.intent):'<p>This will start a production task in Work. Your game files stay untouched.</p>')+
    pair(field('sample','One asset or interaction',wheel?'Wheel and receiving basin':''),field('source','Original source · path or preserved revision'))+
    field('direction','What should the player notice?',original?.intent||'',true)+field('standard','Art direction and expected quality')+
    pair(field('preserve','What must stay the same?'),field('measurements','Measurements, platform or limits'))+
    field('requirements','Construction decisions and open questions',procedure.ask,true)+
    '<label class="check"><input id="wheelStudy" type="checkbox" '+(wheel?'checked':'')+'>Include the wheel repair example across ten disciplines</label><div id="wheelQuestions"></div>'+
    '<p>Keep a separate copy of the editable source. Frontier records the source location and preserves attached stills. It does not duplicate the source project.</p>'+btn('createStudy','Create sample brief','primary'),back)
  const update=()=>$('#wheelQuestions').innerHTML=$('#wheelStudy').checked?lib.wheel.map(x=>'<div>'+esc(x)+'</div>').join(''):''
  $('#wheelStudy').onchange=update;update()
  on('createStudy',async()=>{
   const inputs=Object.fromEntries(['sample','source','direction','standard','preserve','measurements','requirements'].map(k=>[k,val(k)]))
   const r=await fx('craft_start',{...inputs,lesson:procedure.id,task:taskId,area,issue,wheel:$('#wheelStudy').checked})
   await loadWorkspace();studies=await fx('craft_list');await study(r.study)
  })
 }

 const captures=()=>model.events.filter(e=>e.event==='capture')
 async function study(id,tab='plan'){
  routeState({study:id,section:tab})
  model=await fx('craft_open',{study:id});const s=model.events[0]
  const header=pageTitle('',s.sample)+'<p>'+esc(model.state)+'</p>'
  const tabs={plan:'Assignment',evidence:'Captures',compare:'Compare & mark',history:'Revisions',decision:'Method review'}
  show(header+'<div class="row craftTabs">'+Object.entries(tabs).map(([k,v])=>btn('ct'+k,v,k===tab?'primary':'')).join('')+'</div><section id="craftPanel"></section>',()=>open(taskId))
  for(const k in tabs)on('ct'+k,()=>k===tab?undefined:study(id,k))
  const panel=$('#craftPanel')
  if(tab==='plan'){
   panel.innerHTML=summary('Original task',s.original)+(s.original!==s.direction?summary('Sample direction',s.direction):'')+pair(summary('Art direction',s.standard)+summary('Preserve',s.preserve||'Not specified'),summary('Source',s.source)+summary('Constraints',s.measurements||'Unmeasured'))+summary('Investigate',s.requirements||s.procedure.ask)+s.questions.map(x=>'<p>'+esc(x)+'</p>').join('')+summary('Independent procedure',s.procedure.steps)+summary('Verify',s.procedure.check)+'<div class="row">'+btn('attachFirst','Add evidence','primary')+btn('copyBrief','Copy builder brief')+btn('viewTask','Open production task')+'</div>'+detail('Complete revision brief',pre(model.brief))
   on('copyBrief',async()=>{await navigator.clipboard.writeText(model.brief);$('#copyBrief').textContent='Copied'})
   on('attachFirst',()=>study(id,'evidence'))
   on('viewTask',()=>{modal.close();return openGame(project,'review',model.task)})
  }
  if(tab==='evidence')evidence(panel)
  if(tab==='compare')compare(panel)
  if(tab==='history'){
   let rows=model.events.slice(1).reverse()
   panel.innerHTML=rows.map(r=>'<section class="craftItem"><small>#'+r.id+' · '+esc(r.date)+' UTC</small>'+(r.event==='capture'?summary(r.view+' · '+r.version,r.setup)+pre(r.path||r.text)+(r.sha256?detail('Original SHA-256',pre(r.sha256)):''):r.event==='decision'?summary(r.verdict,r.text):summary('Keep',r.keep)+summary('Change',r.change)+summary('What we learned',r.text)+btn('revisit'+r.id,'See marked comparison'))+'</section>').join('')||'<p>Attach the original and gameplay stills to begin.</p>'
   rows.filter(r=>r.event==='feedback').forEach(r=>on('revisit'+r.id,()=>compare(panel,r)))
  }
  if(tab==='decision')decision(panel)
 }
 const save=async(action,data,tab)=>{
   if(project!==projectKey)throw Error('Project changed. Reopen the study.')
   let r=await fx('craft_'+action,{study:model.study,latest:model.latest,...data})
   await study(r.study,tab)
 }
 function evidence(panel){
  const options=lib.views.filter(v=>v!=='Combined gameplay'||model.state==='Method approved')
  const past=captures(),images=past.filter(c=>c.sha256)
  const missing=options.find(v=>!past.some(c=>c.view===v))
  const frames=page==='review'&&task===model.task?['before','after'].filter(id=>$('#'+id)?.tagName==='VIDEO'):[]
  panel.innerHTML='<p>Use the same pose, lens, distance, lighting and exposure. Export gray, wireframe and side views from the source tool. Filters on gameplay cannot establish geometry.</p>'+
  pair(choose('kind','Evidence type',opts(options,missing)),field('version','Asset or build version'))+
  field('conditions','Comparison setup · camera, pose, lighting or test conditions',past.at(-1)?.setup||'')+
  '<div id="stillPath">'+field('filePath','Exported still · PNG, JPEG or WebP')+'<div class="row">'+btn('pickStill','Choose file')+frames.map((f,i)=>btn('take'+f,'Use paused '+(f==='before'?'original':'candidate'))).join('')+'</div><p id="frameLabel"></p></div><div id="metrics">'+field('numbers','Before and after · hardware, settings, runs and frame time in ms','',true)+'</div>'+
  '<div class="row space">'+btn('storeImage','Save capture','primary')+btn('doCompare','Compare captures')+'</div>'+
  '<div class="craftGrid">'+images.map(c=>'<div><img src="'+picture(c.id)+'" alt="'+esc(c.view)+'"><small>#'+c.id+' · '+esc(c.view)+' · '+esc(c.version)+'</small></div>').join('')+'</div>'+past.filter(c=>!c.sha256).map(c=>summary(c.version+' · '+c.setup,c.text)).join('')
  let frame=null
  function mode(){$('#metrics').hidden=val('kind')!=='Performance';$('#stillPath').hidden=!$('#metrics').hidden}
  $('#kind').onchange=mode;mode()
  on('doCompare',()=>study(model.study,'compare'))
  const clear=()=>{frame=null;$('#frameLabel').textContent=''}
  $('#filePath').oninput=clear
  on('pickStill',async()=>{let p=await api('pick');if(p){clear();$('#filePath').value=p}})
  frames.forEach(f=>on('take'+f,()=>{
   const v=$('#'+f);v.pause()
   if(!v.videoWidth||v.seeking||v.readyState<2)throw Error('Pause the footage on a loaded frame first.')
   let canvas=document.createElement('canvas');canvas.width=v.videoWidth;canvas.height=v.videoHeight
   canvas.getContext('2d').drawImage(v,0,0)
   frame={frame:canvas.toDataURL('image/jpeg',.95).split(',')[1],origin:v.getAttribute('src').split('?')[0],seconds:v.currentTime}
   $('#kind').value=f==='before'?'Current gameplay':'Revised gameplay'
   $('#filePath').value='';$('#frameLabel').textContent='Frame at '+v.currentTime.toFixed(3)+' s · JPEG copy'
  }))
  on('storeImage',()=>save('capture',{view:val('kind'),version:val('version'),setup:val('conditions'),...(val('kind')==='Performance'?{text:val('numbers')}:frame||{path:val('filePath')})},'evidence'))
 }
 function compare(panel,previous){
  const shots=captures().filter(c=>c.sha256)
  if(shots.length<2){panel.innerHTML='<p>Add at least two different stills first.</p>'+btn('toCaptures','Add evidence');on('toCaptures',()=>study(model.study,'evidence'));return}
  let rect=previous?.rect||null
  const select=(which,name,current)=>choose(which,name,shots.map(c=>selectOption(String(c.id),'#'+c.id+' · '+c.view+' · '+c.version,String(current))).join(''))
  panel.innerHTML=pair(select('leftShot','Compare from',previous?.left||shots[0].id),select('rightShot','Mark this image',previous?.right||shots.at(-1).id))+'<div id="comparison"></div><p id="controlCheck"></p><div class="row">'+btn('clearMark','Clear region')+'<small id="regionText"></small></div>'+pair(field('keepPart','Preserve',previous?.keep||'',true),field('changePart','Revise before adding detail',previous?.change||'',true))+field('learned','What worked or failed?',previous?.text||'')+btn('sendRevision','Add revision to the task brief','primary')
  const shot=which=>shots.find(c=>c.id===+val(which+'Shot'))
  function paint(){
    const el=$('#mark')
    el.hidden=!rect
    if(rect)['left','top','width','height'].forEach((k,i)=>el.style[k]=rect[i]*100+'%')
    $('#regionText').textContent=rect?'Marked region · '+rect.map(n=>Math.round(n*100)+'%').join(' / '):'Drag over the right image or leave the whole frame selected.'
  }
  function renderPair(){
   const l=shot('left'),r=shot('right')
   const image=(c,mark)=>'<div><div class="still" '+(mark?'id="annotate"':'')+'><img draggable="false" alt="'+esc(c.view)+'" src="'+picture(c.id)+'">'+(mark?'<div id="mark"></div>':'')+'</div><small>'+esc(c.width+' × '+c.height+' · '+c.setup)+'</small></div>'
   $('#comparison').innerHTML=pair(image(l,false),image(r,true))
   $('#controlCheck').textContent=l.width!==r.width||l.height!==r.height||l.setup!==r.setup?'Different dimensions or conditions. Use this as a reference comparison only.':'Recorded conditions match. Confirm the actual framing, pose and exposure visually.'
   const surface=$('#annotate')
   let down
   function point(e){let b=surface.getBoundingClientRect();return [(e.clientX-b.left)/b.width,(e.clientY-b.top)/b.height].map(n=>Math.max(0,Math.min(1,n)))}
   surface.onpointerdown=e=>{e.preventDefault();surface.setPointerCapture(e.pointerId);down=point(e)}
   surface.onpointermove=e=>{if(!down)return;let [x,y]=point(e);rect=[Math.min(x,down[0]),Math.min(y,down[1]),Math.abs(x-down[0]),Math.abs(y-down[1])];paint()}
   surface.onpointerup=surface.onpointercancel=()=>{down=null;if(rect&&(!rect[2]||!rect[3]))rect=null;paint()}
   paint()
  }
  $('#leftShot').onchange=$('#rightShot').onchange=()=>{rect=null;renderPair()}
  renderPair()
  on('clearMark',()=>{rect=null;paint()})
  on('sendRevision',()=>save('feedback',{left:shot('left').id,right:shot('right').id,keep:val('keepPart'),change:val('changePart'),text:val('learned'),rect},'history'))
 }
 function decision(panel){
  const rows=captures(),approved=model.state==='Method approved'
  panel.innerHTML=pageTitle('One sample before wider use',model.state)+
   '<p>Confirm the original source is safe. Review the reference and both gameplay passes. Check any required native views and cost before approving the method.</p>'+
   '<div class="proofList">'+lib.views.map(v=>{let c=rows.filter(x=>x.view===v).at(-1);return summary(v,c?'#'+c.id+' · '+c.version:'No evidence')}).join('')+'</div>'+
   '<p>Approval applies only to the recorded method and scope. No related asset is edited automatically. Add a combined gameplay capture after using the method.</p>'+
   field('decisionText','Method, applicable assets, exceptions and remaining checks','',true)+
   '<div class="row">'+btn('revise','Request another pass')+(approved?btn('combined','Record combined review','primary'):btn('approveMethod','Approve sample method','primary'))+'</div>'
  for(let [id,verdict] of Object.entries({revise:'Revise sample',combined:'Combined result reviewed',approveMethod:'Method approved'}))on(id,()=>save('decide',{verdict,text:val('decisionText')},'history'))
 }
 return {button,open}
})()

