let workspace, profile, games, active, lastPage=0
const clockText=x=>new Date(x).toLocaleString([], {month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})
const item=(id,title,body,icon)=>'<button id="'+id+'" class="action"><span aria-hidden="true">'+icon+'</span><span><b>'+title+'</b><small>'+body+'</small></span><i>→</i></button>'
const selectOption=(x,name,v)=>'<option value="'+esc(x)+'" '+(v===x?'selected':'')+'>'+esc(name)+'</option>'
const dateLabel=s=>s?clockText(s.when):'No scan yet'
function changeURL(){history.replaceState(null,'',project?'/?project='+encodeURIComponent(project)+'&page='+page+(task&&page==='review'?'&task='+task:''):'/')}
function menu(){
 const inside=page!='home'&&!!project
 $('#projects').hidden=!active.length||!front.complete;$('#memory').hidden=!project||!front.complete
 all('nav button').forEach(b=>b.hidden=false)
 $('.logo').lastChild.nodeValue='Frontier'
 document.title='[Frontier Studio 21] '+(profile.brand||'Frontier')+' · '+(inside?projects[project]:'My workspace')
}
async function loadWorkspace(){
 workspace=await api('workspace');profile=workspace.profile;games=workspace.games
 active=Object.values(games).filter(g=>profile.games?.[g.id]===g.root)
 projects=Object.fromEntries(active.map(g=>[g.id,g.name]))
 front=await fx('status');if(!front.complete)page='home';if(!projects[project]){project='';task=0;page='home'}
 if(!project&&active.length)project=active.find(g=>g.id===localStorage.lastGame)?.id||active[0].id
 if(project&&front.complete)localStorage.lastGame=project
 $('#projects').innerHTML=active.map(g=>selectOption(g.id,g.name,project)).join('')
 menu()
}
async function navigate(to){
 if(!project&&to!=='home')return chooseRoute(to)
 page=to;lastPage++;menu();changeURL();scrollTo(0,0)
 try{await render()}catch(e){view.innerHTML='<section class="card"><h2>Could not open this view</h2><p>'+esc(e.message)+'</p>'+btn('again','Retry')+'</section>';on('again',()=>navigate(to))}
}
async function openGame(k,to='review',id=0){
 project=k;if(projects[k])localStorage.lastGame=k;task=id;passId=selected=0;$('#projects').value=k;await navigate(to)
}
function officeActions(){
 return '<div class="actions">'+item('guided','Guided setup for a new game','Start with an idea. Review the files before creation.','＋')+item('adoption','Scan an existing game','Inspect one project before bringing it in.','⌕')+item('searchGames','Find games in a folder','Look for game projects in a folder you choose.','▤')+'</div>'
}
function wireOffice(){
 on('guided',()=>Guided.open('new'));on('adoption',()=>wizard('adopt'));on('searchGames',discover)
 on('resumeSetup',()=>wizard(workspace.draft.mode,workspace.draft))
 on('forgetDraft',async()=>{await api('draft',{value:null});await home()})
}
function resumeDraft(){
 return workspace.draft?'<div class="row card space"><b>Unfinished setup · '+esc(workspace.draft.name||workspace.draft.root||'Untitled game')+'</b>'+btn('resumeSetup','Resume setup','primary')+btn('forgetDraft','Discard draft')+'</div>':''
}
function choices(){
 return Object.values(games).map(g=>'<label class="choice"><input type="checkbox" name="game" value="'+esc(g.id)+'"><span><b>'+esc(g.name)+'</b><code>'+esc(g.root)+'</code><small>'+esc(g.adapter)+(g.available?'':' (folder offline)')+'</small>'+(g.extra.length?'<small>Related folders: '+esc(g.extra.join(', '))+'</small>':'')+'</span></label>').join('')||'<p>No games are registered yet.</p>'
}
async function libraryHome(){
 await loadWorkspace()
 if(!profile.when)return settings()
 let cards=active.map((g,i)=>{
 let recent=g.tasks[0],counts=g.scan?.counts
 return '<section class="game"><div><span class="eyebrow">'+esc(g.adapter)+'</span><h2>'+esc(g.name)+'</h2><code>'+esc(g.root)+'</code></div><div class="gameinfo"><h3>'+esc(!g.available?'Folder offline':recent?recent.state:'No open task')+'</h3><p>'+esc(recent?.intent||g.milestone)+'</p><small>'+esc(dateLabel(g.scan))+(counts?' · '+counts.fix+' fixes to review · '+counts.blocked+' blocked · '+counts.check+' questions':' · Saved inventory only')+'</small></div><div class="row">'+btn('open'+i,recent?'Resume #'+recent.id:'Open project','primary')+btn('ask'+i,'New task')+btn('check'+i,'Check setup')+'</div></section>'
 }).join('')
 view.innerHTML='<div class="row between welcome"><div><span class="eyebrow">My workspace</span><h1>'+(profile.name?'Welcome back, '+esc(profile.name):'What are we working on?')+'</h1><p>'+active.length+' active · '+(Object.keys(games).length-active.length)+' other registered projects</p></div><div class="row">'+btn('edit','Profile & game selection')+(active.length?btn('allScan','Scan active games','primary'):'')+'</div></div>'+resumeDraft()+officeActions()+'<h2 class="sectiontitle">Your games</h2>'+(cards||'<p>No active games. Select registered projects above or bring one in.</p>')+'<div class="row space">'+btn('refresh','Refresh activity')+'<small id="fresh">Read from the local ledger just now</small></div>'
 wireOffice();on('edit',()=>settings());on('allScan',()=>scanGames(active));on('refresh',home)
 active.forEach((g,i)=>{on('open'+i,()=>openGame(g.id,g.tasks.length?'review':'setup',g.tasks[0]?.id));on('check'+i,()=>openGame(g.id,'health'));on('ask'+i,async()=>{await openGame(g.id,'review');start()})})
}
async function discover(){
 let root=await api('pick',{folder:true});if(!root)return
 dialog('<h2>Find game projects</h2><p>Look up to four folders deep for Unreal, Unity, Loop, Godot and Workbench project files. Archives, work folders and links are skipped. Results are suggestions only.</p>'+pre(root)+btn('discover','Find projects','primary'))
 on('discover',async()=>{
 let d=await api('discover',{root})
 dialog('<h2>Found '+d.found.length+' project files</h2><p>'+d.visited+' folders checked. '+d.skipped+' unavailable.'+(d.partial?' Limit reached. Try a narrower folder.':'')+'</p>'+d.found.map((x,i)=>'<div class="list">'+pre(x.path)+btn('candidate'+i,'Review this project')+'</div>').join('')+btn('manual','Choose another folder'))
 d.found.forEach((x,i)=>on('candidate'+i,()=>{let match=Object.values(games).find(g=>x.root.toLowerCase()===g.root.toLowerCase()||x.root.toLowerCase().startsWith(g.root.toLowerCase()+'\\'));if(match){modal.close();settings();toast('This is inside '+match.name+'. Confirm its registered root here.')}else wizard('adopt',{root:x.root})}))
 on('manual',()=>wizard('adopt'))
 })
}
async function scanGames(list){
 const items=[...list], results=[]
 dialog('<h2>Checking your selected games</h2><p>No game files will be changed.</p><div id="progress" role="status"></div>')
 for(let g of items){
 if(!modal.open||!$('#progress'))break
 $('#progress').insertAdjacentHTML('beforeend','<div class="list"><b>'+esc(g.name)+'</b> · reading '+esc(g.root)+'</div>')
 try{let d=await api('scan',{project:g.id});results.push({g,d})}catch(e){results.push({g,error:e.message})}
 }
 if(!modal.open||!$("#progress"))return
 dialog('<h2>What needs attention?</h2>'+results.map(({g,d,error},i)=>'<div class="list"><h3>'+esc(g.name)+'</h3>'+(error?'<p>'+esc(error)+'</p>':'<p>'+summaryLine(d)+'</p>'+d.issues.filter(f=>['fix','blocked'].includes(f.kind)).map(f=>'<p>'+esc(f.why)+'</p>').join('')+btn('result'+i,'Review findings','primary'))+'</div>').join('')+'<p class="muted">The scan refreshed the Workbench inventory only. Every repair needs a separate decision.</p>')
 results.forEach(({g},i)=>on('result'+i,()=>{modal.close();return openGame(g.id,'health')}))
 if(page=='home')await home()
}
function summaryLine(d){
 let c=d.summary.counts
 return [c.fix?c.fix+' proposed repair'+(c.fix==1?'':'s'):'No automatic repair needed',c.blocked?c.blocked+' blocked':'',c.check?c.check+' to investigate':'',c.keep?c.keep+' to leave in place':''].filter(Boolean).join(' · ')
}
async function health(run=false){
 let k=project,g=games[k]
 if(!g)return home()
 const heading='<div class="row between"><div><h1>Directory notes</h1><code>'+esc(g.root)+'</code></div>'+btn('auditHistory','See past changes')+'</div>'
 if(run)view.innerHTML=heading+'<p role="status" class="space">Reading project files, references and builder instructions…</p>'
 let d=await api(run?'scan':'scanResult',{project:k})
 if(page!='health'||project!=k)return
 if(!d){
 view.innerHTML=heading+'<div class="card space"><h2>Scan this game now?</h2><p>Check the active project, build inputs, folder map, existing instructions and reference paths.'+esc(g.extra.length?' Also inspect '+g.extra.join(', ')+'.':'')+'</p><p>Only the Workbench inventory and report will be saved. No game edits, editor launches or personal saves.</p>'+btn('scan','Scan this project','primary')+'</div>'
 }else{
 games[k].scan=d.summary
 view.innerHTML=heading+directoryBody(d,true)
 bindNotes(d)
 d.issues.forEach((f,i)=>{
 let args={stamp:d.stamp,issue:f.id}
 for(let [id,decision] of [['keep','Keep as is'],['later','Later'],['undoChoice','Reopen']])on(id+i,async()=>{
 dialog('<h2>'+decision+'</h2><p>'+esc(f.title)+'</p>'+field('why','Reason for the next session (optional)')+btn('saveChoice','Save decision','primary'))
 on('saveChoice',async()=>{await api('disposition',{...args,decision,reason:val('why')});modal.close();await health()})})
 on('builder'+i,()=>{let related=linkedTask(g,f);if(related)return openGame(k,'review',related.id);start();$('#intent').value=[f.title,f.why,f.action,f.verify,...f.paths,...referenceLines(f)].filter(Boolean).join('\n');$('#begin').textContent='Create investigation task'})
 on('fix'+i,async()=>{
 let preview=await api('fixPreview',args)
 dialog('<span class="eyebrow">'+esc(g.name)+'</span><h2>Apply this correction?</h2><p>'+esc(f.why)+'</p><p>I will apply only these changes, save a rollback record and verify the result on disk.</p>'+pre({folder:d.root,create:preview.directories,files:Object.keys(preview.diffs)})+diff(preview.diffs)+'<div class="row">'+btn('confirmFix','Apply this change and verify','primary')+btn('noFix','Leave unchanged')+'</div>')
 on('noFix',()=>modal.close())
 on('confirmFix',async()=>{let {result}=await api('fixApply',{...args,approve:true,review:preview.review});await health();dialog('<h2>Verified on disk</h2><p>Change #'+result.entry+' · '+esc([...result.files,...result.directories].join(', '))+'</p><p>Backup</p>'+pre(result.backup)+btn('history','View change and rollback'));on('history',()=>{modal.close();return navigate('corrections')})})
 })
 })
 }
 on('scan',async()=>{try{await health(true)}catch(e){await health();throw e}})
 on('auditHistory',()=>navigate('corrections'))
}


function wizard(mode,seed={}){
 const fresh=mode=='new',s={...seed,mode},titles=fresh?['Your idea','Player experience','Tools and location','Review and create']:['Project folder','Check my assumptions','Your direction','Review setup']
 let step=s.step||0,preview
 function collect(){
 for(let e of article.querySelectorAll('input,textarea,select'))s[e.id]=e.value
 s.step=step
 }
 function config(){
 return {project:s.key,root:s.root,extra:(s.extra||'').split('\n').filter(Boolean),config:{name:s.name,engine:s.engine||'detected',tools:s.tools||'',initializer:s.tools||'',goal:s.idea||'',experience:s.experience||'',endpoint:s.endpoint||'',boundary:s.bound||s.milestone||'',milestone:s.milestone||'',acceptance:[s.check||s.milestone||'Confirm scope'],template:'blank',platforms:[s.platform||'Windows'],mode:'narrative',conditions:[s.endpoint||'Open'],extra_folders:Object.fromEntries((s.folders||'').split('\n').filter(x=>x.trim()).map(x=>{let i=x.indexOf('=');if(i<1)throw Error('Give each extra folder a name and purpose separated by =');return [x.slice(0,i).trim(),x.slice(i+1).trim()]}))}}
 }
 function question(id,name,example='',large=false){return field(id,name,s[id],large)+(example?'<small>'+esc(example)+'</small>':'')}
 function locationFields(){return question('root',fresh?'New or empty project folder (full path)':'Which folder contains the game?')+btn('pick','Browse folders')+(fresh?'':question('extra','Related projects · optional','One absolute folder per line. They will remain separate.',true))}
 function show(){
 let content=''
 if(fresh){
 if(step===0)content='<p>Start with the idea. You can change it before any files are created.</p>'+question('name','What do you call the game?')+question('idea','In your own words, what do you want to make?','For example, a quiet exploration game about restoring an old lighthouse.',true)
 if(step===1)content=question('experience','What should the player do and feel?','Describe one moment you want them to remember.',true)+question('endpoint','How does a successful session end?')+question('milestone','What do you want to play first?')+question('check','How will you know it works?')+question('bound','What should stay out of this first pass?')
 if(step===2)content=detail('Compare production choices', '<p>For a mobile puzzle, test touch input on a real device early. Loop offers playable previews and project tools, but store packaging still requires platform checks. A browser prototype is easy to share but needs a separate plan for native delivery.</p><p>For a 3D game, Unreal provides animation, lighting and editor automation. Budget for larger builds, asset imports and version upgrades. For an existing game, preserve its toolchain until a trial proves migration worthwhile.</p>')+'<label>Which tools will you use?<select id="engine"><option value="">Compare and choose a tool</option>'+[['web','Browser · blank starting page'],['unreal','Unreal Engine'],['loop','Loop Engine'],['custom','Another engine or tool']].map(([k,n])=>selectOption(k,n,s.engine)).join('')+'</select></label><p id="engineHint"></p>'+question('platform','Target platform','Defaults to Windows.')+question('tools','Tools or custom initialization instructions')+locationFields()+question('folders','Additional folders · optional','One per line, for example Story = Dialogue and notes.',true)
 }else{
 if(step===0)content='<p>Read the folder first. No project files or records will change during this preview.</p>'+locationFields()
 if(step===1)content='<p>I detected <b>'+esc(preview.adapter)+'</b> and indexed '+preview.files.toLocaleString()+' files. Correct anything that belongs to a different build or was missed.</p>'+Object.entries(preview.map).map(([k,v],i)=>field('role'+i,k,s['role'+i]??v)).join('')+detail('Detected instructions and commands',pre([...preview.instructions,...preview.commands]))
 if(step===2)content=question('name','Game name')+question('idea','What are you building?')+question('experience','What should the player experience?')+question('milestone','Which milestone is active?')+question('endpoint','What is the intended outcome?')+question('check','How should the builder check this?')+question('bound','What should the builder leave alone?')
 }
 if(step===3){
 content='<p><b>'+esc(s.name)+'</b> · '+esc(s.root)+'</p><p>'+esc(s.idea)+'</p><p>First milestone · '+esc(s.milestone||'Still open')+'</p>'+question('key','Project ID · used by builders')+(fresh?'<p>'+(preview.create_root?'Studio will create this folder.':'Studio will use this empty folder.')+'</p><h3>Folders and purpose</h3>'+Object.entries(preview.directories).map(([n,desc])=>'<div class="list"><code>'+esc(n)+'/</code> '+esc(desc)+'</div>').join('')+'<h3 class="space">Files to create</h3>'+pre(preview.files.join('\n'))+'<p>'+esc(preview.initializer)+'</p>':'<h3>Save this map in Workbench</h3>'+Object.keys(preview.map).map((k,i)=>'<p>'+esc(k)+' · '+esc(s['role'+i]||'Unconfirmed')+'</p>').join('')+'<p>No files will be moved or edited. Review any suggested fixes separately.</p>')+'<p class="warn">This adds the project to your active workspace. Go back to change any answer.</p>'
 }
 dialog('<div class="steps">'+titles.map((n,i)=>'<span '+(i===step?'aria-current="step"':'')+'>'+esc(n)+'</span>').join('')+'</div><h2>'+titles[step]+'</h2>'+content+'<div class="row space">'+(step?btn('prev','Back'):'')+btn('suspend','Save for later')+btn('nextStep',step===3?(fresh?'Create files and add game':'Add this game'):step===0&&!fresh?'Inspect folder':step===2?'Review setup':'Continue','primary')+'</div>')
 modal.scrollTop=0
 on('pick',async()=>{let p=await api('pick',{folder:true});if(p)$('#root').value=p})
 if($('#engine')){let hint=()=>$('#engineHint').textContent={web:'Includes a local page and separate test and shipping builds.',unreal:'Creates authoring folders. Use Unreal Project Browser for the engine project.',loop:'Separates editable models from shipping modules. Use Loop Engine for initialization.',custom:'Enter the exact setup step for your engine below.'}[val('engine')];$('#engine').onchange=hint;hint()}
 on('prev',()=>{collect();step--;show()})
 on('suspend',async()=>{collect();await api('draft',{value:s});modal.close();await navigate('home');toast('Draft saved. No project files created.')})
 on('nextStep',async()=>{
 collect()
 if(step===3){
 let args=config()
 if(!s.key?.trim())throw Error('Enter a project ID.')
 if(fresh&&previewKey!==s.key){preview=await api(mode,args);previewKey=s.key;show();$('#err').textContent='The ID changed. Check the refreshed preview before applying.';return}
 let result=await api(mode,{...args,roles:Object.fromEntries(Object.keys(preview.map||{}).map((k,i)=>[k,s['role'+i]])),apply:preview.review})
 let latest=await api('workspace')
 let p=latest.profile
 await api('profile',{name:p.name||'',brand:p.brand||'Frontier',style:p.style||'Guided',preferences:p.preferences||'',share:p.share||false,games:{...p.games,[s.key]:result.root}})
 await api('draft',{value:null});await loadWorkspace();modal.close()
 await openGame(s.key,'setup')
 dialog('<h2>'+esc(s.name)+' is ready to inspect</h2><p>Saved as '+esc(s.key)+' · ledger #'+result.entry+'</p>'+pre(result.root)+'<p>'+(fresh?'Created and checked the listed files.':'Your folder map was saved. No game files changed.')+' Would you like me to check the setup now?</p>'+btn('planSystems',fresh?'Plan game systems':'Review architecture','primary')+' '+btn('firstCheck','Scan and explain findings')+' '+btn('laterCheck','Show the map'))
 on('planSystems',()=>{modal.close();return Architecture.open(project,fresh?'Library':'Overview')})
 on('firstCheck',async()=>{modal.close();await navigate('health');await health(true)})
 on('laterCheck',()=>modal.close());return
 }
 if(fresh&&step===0&&(!s.name.trim()||!s.idea.trim()))throw Error('Give your project a name and describe the idea.')
 if(fresh&&step===1&&[s.experience,s.endpoint,s.milestone].some(v=>!v.trim()))throw Error('Describe the experience, endpoint and first milestone. You can write “Open” if undecided.')
 if((!fresh&&step===0)||(fresh&&step===2)){
 if(!s.root?.trim())throw Error('Choose a folder first.')
 if(fresh&&await api('folderOccupied',{root:s.root})){
  $('#err').textContent='This folder contains work. Choose an empty folder or inspect the existing one.'
  if(!$('#adoptHere'))$('#err').insertAdjacentHTML('afterend',btn('adoptHere','Inspect this folder'))
  on('adoptHere',()=>wizard('adopt',{root:s.root,idea:s.idea,name:s.name}));return
 }
 if(fresh&&!s.engine)throw Error('Select a tool before requesting a folder preview.')
 let match=Object.values(games).find(g=>g.root.toLowerCase()===s.root.replace(/[\\/]+$/,'').toLowerCase())
 if(match){
 dialog('<h2>'+esc(match.name)+' is already registered</h2><p>'+esc(match.root)+'</p>'+btn('known',profile.games?.[match.id]?'Check this game':'Choose it in My workspace','primary'))
 on('known',async()=>{modal.close();if(profile.games?.[match.id])return openGame(match.id,'health');await navigate('home');settings()});return
 }
 s.name ||=s.root.split(/[\\/]/).filter(Boolean).pop()
 }
 if(fresh&&step===2||!fresh&&step===0||step===2&&!fresh){
 s.key ||= s.name.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'')||'game'
 while(games[s.key])s.key+='-new'
 if(!(step===2&&!fresh)){ $('#err').textContent='Checking the folder. No changes are being made…';preview=await api(mode,config());previewKey=s.key }
 }
 step++;show()
 })
 }
 let previewKey
 if(!fresh&&step>0)step=0
 if(step===3)step=2
 show()
}
async function previewAssignment(key,id){
 const record=await api('review',{project:key,task:id})
 const original=record.records[0], plan=record.records.findLast(r=>r.type==='plan')
 const refs=original.refs||[], photos=refs.filter(r=>r.url&&r.now==='matched'&&/\.(png|jpe?g|webp)$/i.test(r.path))
 const notes=record.records.filter(r=>r.type==='discovery')
 const url=new URL(location.href)
 url.searchParams.set('project',key);url.searchParams.set('task',id)
 history.replaceState(null,'',url.pathname+url.search)
 const facts=notes.map(r=>'<p>'+esc(r.lesson)+'</p>'+anchor(r.file?.url,r.source+(r.line?' '+r.line:''))).join('')
 view.innerHTML='<section class="assignmentPreview"><div class="row between"><h1>'+esc(games[key].name)+' &nbsp; #'+id+'</h1>'+btn('leavePreview','Home')+'</div>'+
 '<div class="assignmentColumns"><div>'+(photos.length?'<figure><img id="assignmentShot"><figcaption id="shotCaption"></figcaption></figure><div class="row">'+btn('previousShot','Previous')+'<select id="shotList" aria-label="Choose a reference">'+photos.map((r,i)=>selectOption(''+i,(i+1)+'  '+(r.note||r.path.split(/[\\/]/).pop()).split('.')[0],'0')).join('')+'</select>'+btn('nextShot','Next')+btn('enlargeShot','Full size')+'</div>':'')+
 detail('Reference files',refs.map(r=>'<p>'+esc(r.path)+'<br>'+esc(r.now)+' '+esc(r.sha256)+'</p>').join(''))+'</div>'+
 '<div><h2>'+esc(plan?.choice||'Original direction')+'</h2><p>'+esc(plan?.behavior||original.intent)+'</p>'+
 (plan?'<h3>Options for review</h3>'+[plan.main,plan.alternate].filter(Boolean).map(x=>'<p>'+esc(x)+'</p>').join('')+detail('Original direction',pre(original.intent))+detail('Proposed work and checks',pre([plan.system,plan.feedback,plan.existing,plan.editable,plan.runtime,plan.test,plan.performance,plan.judge,plan.next].filter(Boolean).join('\n\n'))):'')+
 (notes.length?detail('Research and prior work',facts):'')+'<p>Read-only preview. Complete setup to record decisions in Studio.</p>'+btn('setupPreview','Choose projects')+'</div></div></section>'
 on('leavePreview',()=>navigate('home'));on('setupPreview',()=>settings('home'))
 if(!photos.length)return
 const list=$('#shotList'),photo=$('#assignmentShot')
 function show(i){
  const r=photos[i]
  list.selectedIndex=i
  photo.alt=r.note||'Original reference'
  photo.src=r.url+'?'+token
  $('#shotCaption').textContent=photo.alt
  $('#previousShot').disabled=i===0;$('#nextShot').disabled=i===photos.length-1
 }
 list.onchange=()=>show(list.selectedIndex)
 $('#previousShot').onclick=()=>show(list.selectedIndex-1)
 $('#nextShot').onclick=()=>show(list.selectedIndex+1)
 $('#enlargeShot').onclick=()=>photo.requestFullscreen()
 show(0)
}
async function startStudio(){
 try{
 if(query.get('page')&&['design','builds','work','review','setup','health','corrections'].includes(query.get('page')))page=query.get('page')
 await init()
 const requested=query.get('project'),requestedTask=Number(query.get('task'))
 if(!front.complete&&games[requested]?.tasks?.some(t=>t.id===requestedTask)){
  await previewAssignment(requested,requestedTask)
  return
 }
 if(query.has('guide'))await Guided.open(query.get('guide'),query.get('game')||'');else if(query.has('arch'))await Architecture.open(query.get('arch'),query.get('area'))
 else if(query.has('report')&&!front.complete)await previewNotes(query.get('report'))
 else if(query.has('report')&&projects[query.get('report')]){project=query.get('report');task=0;page='health';menu();$('#projects').value=project;await render()}
 else if(page==='home'&&!query.get('panel'))changeURL()
 await restorePanel()
 setInterval(async()=>{
 if(document.hidden||modal.open||!project||!games[project])return
 let key=project
 try{
 let state=await api('activity',{project:key})
 if(project===key && (state.last!==games[key].last||state.when!==(games[key].scan?.when??null))&&!$('#notice')){
 view.insertAdjacentHTML('afterbegin','<div id="notice" class="row warn">New activity is available. Your work hasn’t been replaced. '+btn('readChanges','Refresh')+'</div>')
 on('readChanges',async()=>{await loadWorkspace();await navigate(page)})}
 }catch(e){if(!$('#offline'))view.insertAdjacentHTML('afterbegin','<p id="offline" class="warn">Service disconnected. Reopen Frontier from the launcher before saving.</p>')}
 },20000)
 }catch(e){view.innerHTML='<h2>Unable to load the workspace</h2><p>'+esc(e.message)+'</p><p>Open Frontier from the installed shortcut to reconnect.</p>'}
}
/* boot in frontier.js */


function directoryLead(s){
 if(!s)return 'Check the game folder, build inputs and instructions.'
 if(s.counts.blocked)return 'Review failed checks before changing files.'
 if(s.counts.fix)return 'Review proposed changes to the project instructions.'
 return 'Find the active files and see what would break if you moved them.'
}
function linkedTask(g,f){
 return ['wheel','win'].includes(f.id)&&g.tasks.find(t=>new RegExp('\\b'+f.id+'\\b','i').test(t.intent))
}
function referenceLines(f){
 return (f.references||[]).map(x=>Array.isArray(x)?x.join('\n'):String(x))
}
function directoryBody(d,live){
 return '<div class="inspectTabs">'+btn('standardNotes','Setup checks')+btn('inspectTab','File inspection')+'</div><div id="inspectPanel" hidden></div><div id="standardPanel">'+standardNotes(d,live)+'</div>'
}
function standardNotes(d,live){
 const s=d.summary,entry=d.map['Active game']||'',unreal=entry.endsWith('.uproject'),loop=entry==='loop.project.json'
 const context=entry.startsWith('outputs/SampleLevel/')?'Keep Sample Level under outputs. It contains the active game. The build folders below are locations found on disk. Check the version before using a build.':loop&&d.project==='puzzle-example'?'Edit the modules in src. The build script writes them into loop.project.json, so direct changes there can be lost.':unreal?'Use the Unreal Content Browser for asset moves so the editor can track references.':'Check the project entry and its dependencies before moving files.'
 const pathList=Object.entries(d.map).filter(([k,v])=>v&&k!=='Active game').map(([k,v])=>'<dt>'+esc(loop&&k==='Runtime'?'Game code':k==='Builds'?'Build folders':k)+'</dt><dd><code>'+esc(v).replaceAll('/','/<wbr>')+'</code></dd>').join('')
 function note(f,i,first){
  const decision=f.decision?.choice, deferred=decision&&decision!=='Reopen',related=linkedTask(games[d.project],f)
  const refs=referenceLines(f)
  const evidence=pre([...f.paths,...refs].join('\n'))+(f.proof?'<p>'+esc(f.proof)+'</p>':'')+(f.diff?diff({'AGENTS.md':f.diff}):'')
  const choices=deferred?btn('undoChoice'+i,'Reopen')+'<small>'+esc(f.decision.reason)+'</small>':(f.kind==='fix'?btn('fix'+i,'Review proposed fix'):f.kind!=='keep'?btn('builder'+i,related?'Open task #'+related.id:'Prepare a task'):'')+btn('keep'+i,'Keep as is')+btn('later'+i,'Decide later')
  const verify=level()==='Guided'&&f.id.startsWith('route-')?'Compare the original file with the packaged copy, then run the walkthrough and confirm which table the game loads.':f.verify
  const source=refs[0]?.split('\n')[0]||f.paths[0]
  return '<details class="fileNote" data-note="'+i+'" '+(first?'open':'')+'><summary>'+esc(f.title)+(deferred?' ('+esc(decision)+')':'')+'</summary><div><p>'+esc(f.why)+'</p><p>'+esc(f.action)+'</p>'+(source?'<code>'+esc(source)+'</code>':'')+(verify?'<p><b>How to check</b><br>'+esc(verify)+'</p>':'')+detail('Files and evidence',evidence)+'<div class="row">'+btn('copyNote'+i,'Copy for helper')+(live?choices:'')+'</div></div></details>'
 }
 let first=true
 const groups=[['Needs attention',f=>['blocked','fix'].includes(f.kind)||f.id==='block-doc'],['Keep in place',f=>f.kind==='keep'],['Needs a separate check',f=>f.kind==='check'&&f.id!=='block-doc']].map(([name,match])=>{
  const rows=d.issues.map((f,i)=>({f,i})).sort((a,b)=>Number(b.f.id.startsWith('route-'))-Number(a.f.id.startsWith('route-'))).map(({f,i})=>{if(!match(f))return '';let html=note(f,i,first);first=false;return html}).join('')
  return rows?'<section><h2>'+name+'</h2>'+rows+'</section>':''
 }).join('')
 const checks=Object.entries(d.checks.checks).map(([name,ok])=>'<li>'+esc(name)+' <strong>'+(ok?'Passed':'Check required')+'</strong></li>').join('')
 return '<div class="dirBar"><span>'+esc(dateLabel(s))+'<br>'+s.files.toLocaleString()+' files in the inventory. '+s.passed+' of '+s.total+' file checks passed. Gameplay was not tested.</span>'+(live?btn('scan','Check setup again','primary'):'')+'</div><div class="dirGrid"><div><input type="search" aria-label="Search notes and file paths" id="findNote" placeholder="Search notes and file paths"><p id="noNote" hidden>No matching note. This search covers recorded findings only.</p>'+(groups||'<h2>No findings recorded</h2>')+'</div><div><section class="dirMap"><h2>Where to work</h2><code>'+esc(entry)+'</code><p>'+esc(context)+'</p><dl>'+pathList+'</dl></section>'+detail('File checks','<ul>'+checks+'</ul>')+detail('Inventory changes','<p>'+s.added+' paths appeared and '+s.removed+' disappeared since the last inventory. Up to 30 shown per group.</p>'+pre(d.changes))+(d.skipCount?detail('Skipped paths ('+d.skipCount+')',pre(d.skipped)):'')+'</div></div>'
}
function bindNotes(d){
 inspectionTabs(d.project).catch(error)
 const search=$('#findNote')
 const clean=s=>s.toLowerCase().replaceAll('\\','/')
 const notes=all('.fileNote').map(el=>({el,open:el.open,text:clean(el.textContent)}))
 search.oninput=()=>{
  const term=clean(search.value.trim())
  routeState({note:term||null})
  for(const n of notes){
   n.el.hidden=!n.text.includes(term)
   n.el.open=term?!n.el.hidden:n.open
   const proof=n.el.querySelector('details')
   if(term&&clean(proof.textContent).includes(term))proof.open=true
   else if(level()!=='Detailed')proof.open=false
  }
  for(const s of all('.dirGrid>div:first-child>section'))s.hidden=!s.querySelector('.fileNote:not([hidden])')
  $('#noNote').hidden=!term||notes.some(n=>!n.el.hidden)
 }
 search.value=new URL(location.href).searchParams.get('note')||''
 if(search.value)search.oninput()
 d.issues.forEach((f,i)=>on('copyNote'+i,async()=>{
  await navigator.clipboard.writeText([d.root,f.title,f.why,f.action,f.verify,...f.paths,...referenceLines(f),'Inspect first. Ask before editing any files.'].filter(Boolean).join('\n'))
  toast('Copied the note and file references.')
 }))
}
async function previewNotes(k=''){
 const choices=Object.values(games).filter(g=>g.scan)
 view.innerHTML='<div class="row between"><h1>Directory notes</h1>'+btn('returnHome','Back to setup')+'</div><label>Saved report<select id="savedGame"><option value="">Choose a game</option>'+choices.map(g=>selectOption(g.id,g.name,k)).join('')+'</select></label><div id="savedNotes"></div>'
 on('returnHome',()=>{routeState({report:null,note:null,inspect:null,match:null});return home()})
 const select=$('#savedGame'),box=$('#savedNotes')
 select.onchange=async()=>{
  let key=select.value
  if(key!==k)routeState({inspect:null,match:null})
  routeState({report:key,note:key===k?new URL(location.href).searchParams.get('note'):null});k=key
  box.textContent=key?'Reading saved notes…':''
  if(!key)return
  try{
   const d=await api('directoryPreview',{project:key})
   if(key!==select.value||!box.isConnected)return
   if(!d){box.textContent='Choose this game in setup to scan its current folder.';return}
   box.innerHTML='<code>'+esc(d.root)+'</code>'+directoryBody(d,false)
   bindNotes(d)
  }catch(e){box.textContent=e.message}
 }
 if(select.value)await select.onchange()
}

async function inspectionTabs(key){
 const panel=$('#inspectPanel'),standard=$('#standardPanel'),live=front.complete&&projects[key]
 const params=()=>new URL(location.href).searchParams
 let data,category=params().get('inspect'),filter=params().get('match')||'',limit=8,watching=false
 const kinds=['Builds','Duplicates','Asset placement','Prior work','All matches']
 function show(enabled){
  standard.hidden=enabled;panel.hidden=!enabled
  $('#standardNotes').setAttribute('aria-pressed',!enabled)
  $('#inspectTab').setAttribute('aria-pressed',enabled)
 }
 on('standardNotes',()=>{show(false);routeState({inspect:null,match:null})})
 on('inspectTab',()=>{show(true);return load()})
 show(!!category)
 async function load(){
  if(!kinds.includes(category))category='Builds'
  routeState({inspect:category,match:filter})
  panel.innerHTML='<p role="status">Reading saved inspection…</p>'
  data=await api('inspectionResult',{project:key})
  if(!panel.isConnected)return
  const help='Compare file contents, locate editable art and review packaged builds and earlier work. Reading a large game can take several minutes. No files will change.'
  panel.innerHTML='<div class="dirBar"><div>'+(data?'<b>'+esc(dateLabel(data))+'</b><br>'+data.count.toLocaleString()+' files in this folder. '+data.hashed.toLocaleString()+' files compared by content.':help)+'</div>'+(live?btn('runInspection',data?'Inspect again':'Inspect files','primary'):'')+'</div><p role="status" id="inspectStatus"></p><div id="inspectionBody"></div>'
  if(!data&&!live)$('#inspectionBody').textContent='Confirm this project in setup to run its first inspection.'
  if(data)display()
  if(live){
   on('runInspection',async()=>watch(await api('inspectFiles',{project:key})))
   if(!watching)await watch(await api('inspectionStatus',{project:key}),true)
  }
 }
 async function watch(state,initial=false){
  if(watching||!panel.isConnected)return
  watching=true
  const button=$('#runInspection'),status=$('#inspectStatus')
  try{
   button.disabled=true
   let reload=!initial||state.running
   while(state.running){
    status.textContent=state.message+' You can keep working.'
    await new Promise(resolve=>setTimeout(resolve,2200))
    if(!status.isConnected)return
    state=await api('inspectionStatus',{project:key})
   }
   if(state.error)status.textContent=state.error
   else if(reload&&status.isConnected&&!panel.hidden)await load()
  }finally{button.disabled=false;watching=false}
 }
 function display(){
  const scope=data.textFiles||0
  $('#inspectionBody').innerHTML='<div class="row kinds">'+kinds.map((name,i)=>btn('kind'+i,name)).join('')+'</div><input id="matchFiles" type="search" aria-label="Search inspection" placeholder="Find a file, folder or reference"><div id="recommendations"></div>'+detail('Inspection scope and exclusions','<p>Only the selected root was inspected. Equal-size nonempty files were compared by SHA-256. '+data.hardLinks+' additional hard-link paths were counted separately. Sizes are logical and can overlap. No disk savings are assumed.</p><p>Checked literal paths in '+scope.toLocaleString()+' text files up to 1 MiB. Relative scripts may be suggestions. Binary editor references, running builds and backup recovery still require verification.</p>'+pre(data.skipped.concat(data.errors))) 
  kinds.forEach((name,i)=>on('kind'+i,()=>{category=name;limit=8;filter='';$('#matchFiles').value='';list()}))
  $('#matchFiles').value=filter
  $('#matchFiles').oninput=e=>{filter=e.target.value;limit=8;list()}
  list()
 }
 function list(){
  routeState({inspect:category,match:filter||null})
  kinds.forEach((name,i)=>$('#kind'+i).setAttribute('aria-pressed',name===category))
  const allMatches=category==='All matches'
  const term=filter.trim().toLowerCase().replaceAll('\\','/')
  const rows=(allMatches?data.groups:data.rows.filter(r=>r.category===category)).filter(r=>!term||JSON.stringify(r).toLowerCase().includes(term))
  const desc={
   Builds:'Review whole packages. Dates come from package files and do not establish release order.',
   Duplicates:'Start with archives, editable art and larger media outside builds. All matches includes engine files and hard links.',
   'Asset placement':'Review editable files mixed with deliveries and working copies. Check links before changing their location.',
   'Prior work':'Check unlinked work first. A missing text reference cannot prove a project was abandoned.',
   'All matches':'Each group shares a SHA-256 digest. Packages may require separate copies.'}
  const visible=rows.slice(0,limit).map(r=>allMatches?{title:r.paths[0],why:r.paths.length+' matching paths across '+r.copies+' file identities. '+r.packaged+' paths in packages. '+r.bytes.toLocaleString()+' bytes each.',action:'Verify the owners of these copies and preserve complete packages.',...r}:r)
  function evidence(r){
   return [r.title,r.why,r.action,...r.paths,...(r.versions||[]),...(r.references||[]),r.sha256,...(r.differences||[]),...(r.excluded||[])].filter(Boolean).join('\n')
  }
  const twins=rows.filter(r=>r.pair)
  const advice=twins.length?'<p><strong>'+twins.length+' matching working copies ('+(twins.reduce((n,r)=>n+r.bytes,0)/2**30).toFixed(2)+' GiB)</strong> Check the scripts before archiving these folders.</p>':''
  $('#recommendations').innerHTML=advice+'<p>'+rows.length.toLocaleString()+' results. '+desc[category]+'</p>'+visible.map((r,i)=>'<details class="fileNote" data-initial="1" '+(!i?'open':'')+'><summary>'+esc(r.title)+'</summary><div>'+(r.status?'<b>'+esc(r.status)+'</b>':'')+'<p>'+esc(r.why)+'</p><p>'+esc(r.action)+'</p>'+(r.excluded?.length?'<p>'+r.excluded.length+' excluded locations need a separate review.</p>':'')+(r.references?.length?'<code>'+esc(r.references.slice(0,2).join('\n'))+'</code>':'')+detail('Paths and evidence',pre(evidence(r)))+btn('copyFinding'+i,'Copy for helper')+'</div></details>').join('')+(rows.length>limit?btn('seeMoreFiles','Show more'):'')
  visible.forEach((r,i)=>on('copyFinding'+i,async()=>{await navigator.clipboard.writeText(data.root+'\n'+evidence(r)+'\nReview only. Ask before changing files.');toast('Copied with evidence.')}))
  on('seeMoreFiles',()=>{limit+=20;list()})
 }
 if(category)await load()
}
