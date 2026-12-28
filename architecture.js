const Architecture=(()=>{
 let key,live,state,scan,lib,tab,topic,search,epoch=0,scenes={},previewMode='Guided'
 const mode=()=>live?level():previewMode
 const save='Persistence and recovery'
 const pages=['Overview','Systems','Evidence','Improvements','Library']
 const call=(action,options={})=>api('frontier',{project:key,action,options})
 const list=rows=>rows.map(x=>'<p>'+esc(x)+'</p>').join('')
 const files=rows=>'<div class="fileList">'+rows.map(x=>'<code>'+esc(Array.isArray(x)?x.join('  '):x)+'</code>').join('')+'</div>'
 function clearPreview(){
  $('header #arcPreview')?.remove();$('header #previewStyle')?.remove();$('#depth').hidden=false
 }
 function entry(){
  const title=view.querySelector('h1')
  if(!title||$('#openArchitecture'))return
  title.insertAdjacentHTML('afterend',btn('openArchitecture',page==='design'?'Plan game systems':'Project architecture'))
  on('openArchitecture',()=>open(project,page==='design'?'Library':page==='builds'?'Evidence':'Overview'))
 }
 function choose(){
  const allGames=Object.values(games)
  dialog('<h2>Review a saved project</h2>'+allGames.map((g,i)=>actionRow('arGame'+i,g.name,g.root)).join(''))
  allGames.forEach((g,i)=>on('arGame'+i,()=>{modal.close();return open(g.id)}))
 }
 async function open(id,area='Overview'){
  if(!games[id]){clearPreview();return home()}
  const ticket=++epoch
  key=id;live=!!(front.complete&&projects[id])
  if(live){project=id;$('#projects').value=id;localStorage.lastGame=id}
  const q=new URL(location.href).searchParams
  topic=q.get('system')||'Travel';search=q.get('term')||''
  page='architecture';task=0;setDepth();all('nav button').forEach(b=>{b.classList.toggle('active',b.dataset.page==='setup');if(b.dataset.page==='setup')b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')})
  view.innerHTML='<h1>Project architecture</h1><p role="status">Reading the project record…</p>'
  const [s,l,art]=await Promise.all([call('architecture',{preview:!live}),call('system_library'),api('productionScenes',{project:id})])
  if(ticket!==epoch||page!=='architecture')return
  state=s;scan=s.scan;lib=l;scenes=art
  if(!Object.hasOwn(lib.topics,topic))topic='Travel'
  draw(pages.includes(area)?area:'Overview',true)
 }
 function draw(area,restore=false){
  tab=area;if(!restore)search='';scrollTo(0,0)
  routeState({guide:null,game:null,depth:null,decision:null,part:null,arch:key,area,system:topic,term:search,page:null,project:null,task:null,report:null,inspect:null})
  clearPreview()
  view.innerHTML='<div id="arch"><div class="row between"><div><h1>Project architecture</h1></div><div class="row">'+(live?btn('archScan',scan?'Inspect again':'Inspect project'):'<select id="arcPreview" aria-label="Saved project">'+opts(Object.keys(games),key)+'</select>'+btn('archSetup','Choose projects'))+btn('archExit',live?'Back to setup':'Home')+'</div></div><div class="inspectTabs">'+pages.map((p,i)=>btn('archTab'+i,p)).join('')+'</div><div id="archBody"></div></div>'
  if(!live){
   $('#archSetup').insertAdjacentHTML('beforebegin','<select id="previewStyle" aria-label="Preview level">'+opts(styles,previewMode)+'</select>')
   $('#previewStyle').onchange=e=>{previewMode=e.target.value;draw(tab,true)}
   $('#arcPreview').innerHTML=Object.values(games).map(g=>selectOption(g.id,g.name,key)).join('')
   $('#arcPreview').onchange=e=>{routeState({system:null,term:null});return open(e.target.value,'Overview')}
   $('#depth').hidden=true
   $('#depth').after($('#previewStyle'));$('.logo').after($('#arcPreview'))
  }
  pages.forEach((p,i)=>{$('#archTab'+i).setAttribute('aria-pressed',p===tab);on('archTab'+i,()=>draw(p))})
  on('archExit',()=>navigate(live?'setup':'home'));on('archSetup',()=>settings('home',2))
  on('archScan',()=>{
   dialog('<h2>Inspect project source?</h2>'+pre(state.root)+'<p>Read source, dependencies, settings and related project notes. Save the inspection locally. No build or game edits.</p>'+btn('confirmArch','Inspect this folder','primary'))
   on('confirmArch',async()=>{await call('architecture_scan',{confirmed:true,root:state.root});modal.close();await open(key)})
  })
  ;({Overview:overview,Systems:planner,Evidence:evidence,Improvements:optionsView,Library:library})[area]()
  if(area==='Improvements'){
   $('#archBody').insertAdjacentHTML('afterbegin',btn('organizeArchives','Organize archives'))
   on('organizeArchives',archives)
  }
 }
 function showTopic(t){topic=t;draw('Systems')}
 function overview(){
  const lead=scan?.findings[0]
  const count=scan?.assets.filter(x=>x[4]==='expanded')||[]
  const summary=scan?[['Source and build files',Object.keys(scan.files).length],['Lines',scan.lines],['Local dependencies',scan.links.length],['Files in Gameplay',Object.keys(scan.files).filter(n=>n.includes('/Gameplay/')).length],['Test names detected',scan.tests.length],['Expanded asset paths on disk',count.length?count.filter(x=>x[3].startsWith('outputs/')).length+' of '+count.length:''],['Local path matches',scan.paths.length]].filter(x=>x[1]).map(([name,v])=>'<div><dt>'+name+'</dt><dd>'+v.toLocaleString()+'</dd></div>').join(''):''
  const first=!!(scan?.plan&&scenes.arch&&scan?.systems?.Travel)
  const t=state.tasks[0],last=state.events.filter(x=>x.op==='system').at(-1)
  const entry=state.game
  const frames=[['arch','The marked arch'],['mark2','The filter beds'],['mark7','The spring'],['wheel','Wheel repair candidate']].filter(([s])=>scenes[s])
  $('#archBody').innerHTML=(lead?'<button class="risk16" id="traceRisk"><b>'+esc(lead.priority)+'</b><span>'+esc(lead.title)+'</span><span>Review evidence ›</span></button>':'')+
  '<div class="overview16"><section><h2>'+esc(entry)+'</h2>'+(frames.length?'<figure id="scene16"></figure><div class="film16">'+frames.map(([n,title],i)=>'<button id="photo'+i+'" aria-label="'+esc(title)+'">'+photo(n,title)+'</button>').join('')+'</div>':'')+
  '<p>'+esc(first?'The playable route leads from the waterworks through the marked gate to the spring and back. Players discover three abilities along the way.':state.milestone)+'</p>'+
  (first?detail('What has been verified?',list(['Recorded on the Sample Level route. Eight progression steps lead to the spring.','Still open. Finding the route without coaching, collision outside the route and physical controller testing.','West District and North Junction remain closed. The settlement study is separate.'])+files(['tasks/plan.md:5','work/SampleRun/README.md:6–18'])):'')+
  (scan?detail('Inspection details','<p>'+esc(scan.active)+'<br>'+esc(dateLabel(scan))+'</p><dl>'+summary+'</dl>'):'')+history()+'</section>'+
  '<section><h2>Continue development</h2><p>'+esc(first?'Can a player find the way down without help and return safely? Check the route and the edges players can wander past.':state.milestone)+'</p>'+
  btn('travel16',first?'Plan the crossing':'Plan a system','primary')+
  (t?'<h3>Latest assignment</h3>'+actionRow('work16',t.intent,t.state):'')+
  (last?'<h3>Last saved direction</h3>'+actionRow('memory16',last.system,last.approved?'Approved requirements':'Draft for review'):'')+
  '<h3>Where next?</h3>'+actionRow('create16','Create something','Plan a character, a place or a new mechanic.')+actionRow('goal1','Organize project files','Review copies and dependencies before moving anything.')+actionRow('goal4','Review improvements',scan?.plan?'Sample Level grouping awaits a decision.':'Plan a change and its checks.')+'</section></div>'
  function frame(i){
   const [n,title]=frames[i]
   $('#scene16').innerHTML=photo(n,title)+'<figcaption>'+esc(title)+(n==='wheel'?' from an isolated candidate':' from the recorded route')+'</figcaption>'
   frames.forEach((x,j)=>$('#photo'+j).setAttribute('aria-pressed',i===j))
  }
  frames.forEach((x,i)=>on('photo'+i,()=>frame(i)));if(frames.length)frame(0)
  on('travel16',()=>showTopic('Travel'))
  if(first){
   $('#travel16').insertAdjacentHTML('afterend',' '+(t?btn('review17','Review delivery'):'')+' '+btn('group17','Organize files'))
   on('review17',()=>t?Guided.open('review/'+t.id,key,mode()):draw('Library'))
   on('group17',()=>Guided.open('group',key,mode()))
  }
  on('create16',()=>draw('Library'));on('memory16',()=>showTopic(last.system))
  on('work16',()=>{if(live)return openGame(key,'review',t.id);if(t.id===66&&scenes.wheel){frame(frames.findIndex(x=>x[0]==='wheel'));toast('Choose this project in setup to review the full clip.')}else settings('work',2)})

  on('goal1',async()=>{if(live)return navigate('health');page='home';clearPreview();routeState({arch:null,area:null,term:null,system:null});await previewNotes(key)})
  on('goal4',()=>draw('Improvements'))
  on('traceRisk',()=>{topic=lead.system;draw('Evidence')});on('pickSystem',()=>draw('Library'))
 }
 function history(t){
  const events=state.events.filter(e=>!t||e.system===t).reverse()
  return events.length?detail('Decision and inspection history',events.map(e=>'<p><b>'+esc(e.date)+' '+esc(e.system||e.op)+'</b><br>'+esc(e.choice||e.summary?.join(', ')||(e.approved?'Owner approved':'Proposal'))+'</p>'+(e.fields?files(Object.entries(e.fields).filter(x=>x[1]).map(([k,v])=>[lib.fields[k],v]))+files(Object.values(e.answers).flat()):'')).join('')):''
 }
 function finder(placeholder,render){
  $('#archBody').insertAdjacentHTML('beforeend','<input type="search" id="arcSearch" placeholder="'+placeholder+'" aria-label="'+placeholder+'"><div id="arcList"></div>')
  $('#arcSearch').value=search
  $('#arcSearch').oninput=e=>{search=e.target.value;routeState({term:search});render()}
  render()
 }
 function library(){
  $('#archBody').innerHTML='<h2>What do you want to make?</h2><div id="creation16"></div>'
  const deep=Object.entries(lib.topics).filter(([k,v])=>v.depth==='Extended procedure')
  $('#creation16').insertAdjacentHTML('beforebegin','<div class="tracks19">'+deep.map(([k,v],i)=>actionRow('deep'+i,v.title,v.start)).join('')+'</div><h3>More starting points</h3>')
  deep.forEach(([k],i)=>on('deep'+i,()=>showTopic(k)))
  const entries=[
   ['Create a character','Character customization',16,'Choose one role and collect front and side references.','Block out proportions against a known doorway. Test joints, clothing and one reach on the intended skeleton.','Import a single character and record a walk, turn and interaction at player distance.'],
   ['Build a town','Construction',1,'Choose the reason the settlement exists. Trace its water, food and access routes.','Lay out one block from the entrance to a working business. Allow deliveries, residents and the player to pass.','Walk the route with no markers and check that the buildings explain their use.'],
   ['Add combat','Health and damage',17,'Pick one threat and a visible warning that gives the player time to react.','Build one attack, one escape and a response to interruption. Match the hit to the animation.','Record a hit, a dodge and a blocked strike. Check that each applies its cost only once.'],
   ['Improve an asset','Asset importing',0,'Pick one reference and preserve the editable original.','Compare outline, depth, attachments and material response under a fixed camera.','Review one neutral model and one in-game capture before repeating the change.'],
   ['Create a recipe','Crafting',22,'Pick a useful item and show the ingredients before asking the player to commit.','Try one recipe with enough materials, then with a full inventory.','Cancel and reopen midway. Verify the item and ingredient counts after each attempt.'],
   ['Design a level','Level management',5,'Choose what the player should notice, learn and accomplish.','Sketch a short path with a landmark, a decision and a safe return. Test at walking speed.','Watch an unaided player and mark each wrong turn before adding signs.'],
   ['Add a region','Travel',23,'Define a reason to leave, the entry conditions and the way back.','Use a temporary crossing to test saving and arrival before producing a new landscape.','Compare frame times, memory use and persistent changes in both directions.'],
   ['Improve the opening','Story progression',22,'Describe the first decision players must understand.','Review the current footage. Change one cue and preserve the parts that already work.','Ask a new player what happened before revealing the objective. Record the answer.']]
  $('#creation16').innerHTML=entries.map(([name],i)=>btn('create'+i,name)).join('')+'<section id="start16"></section>'
  entries.forEach(([name,item,lesson,...steps],i)=>on('create'+i,()=>{
   $('#start16').innerHTML='<h3>'+esc(name)+'</h3><ol>'+steps.map(x=>'<li>'+esc(x)+'</li>').join('')+'</ol><div class="row">'+btn('begin16','Plan the first example','primary')+btn('craft16','Open craft guidance')+btn('copyStart','Copy procedure')+'</div>'
   on('craft16',()=>Craft.open(0,lesson))
   on('begin16',()=>{sessionStorage.setItem('goal16/'+key+'/'+item,JSON.stringify([name,...steps]));showTopic(item)})
   on('copyStart',async()=>{await navigator.clipboard.writeText([name,...steps].join('\n'));toast('Procedure copied.')})
  }))

  let cap=10
  finder('Find a system',function results(){
   const items=Object.entries(lib.topics).filter(([k,v])=>(k+' '+v.group+' '+v.question).toLowerCase().includes(search.toLowerCase()))
   let group=''
   $('#arcList').innerHTML=items.slice(0,cap).map(([name,v],i)=>{let head=group===v.group?'':'<h3>'+esc(v.group)+'</h3>';group=v.group;return head+actionRow('system'+i,name,v.depth+'. '+v.question)}).join('')||'<p>No matching system.</p>'
   if(items.length>cap){$('#arcList').insertAdjacentHTML('beforeend',btn('more16','Show more'));on('more16',()=>{cap+=15;results()})}
   items.slice(0,cap).forEach(([name],i)=>on('system'+i,()=>showTopic(name)))
  })
 }
 function photo(n,title){return scenes[n]?'<img alt="'+esc(title)+'" src="'+esc(scenes[n])+'?'+token+'">':''}
 function sources(t){return t.sources.length?detail('Research',t.sources.map(([name,url])=>'<a href="'+esc(url)+'" target="_blank" rel="noopener noreferrer">'+esc(name)+'</a>').join('')):'<p class="muted16">Planning example. Independent research is still open.</p>'}
 function planner(){
  $('#archBody').innerHTML='<div id="planning"></div>'
  Guided.mount($('#planning'),topic,key,mode(),()=>draw('Library'))
 }
 function archives(){
  const box=$('#archBody'),projectId=key
  box.innerHTML='<h2>Organize archives</h2>'+btn('arcBack','Back to improvements')+btn('arcScan','Find archive candidates')+btn('arcAudit','Check historical moves')+(live?btn('arcHistory','Review saved plans'):'<p>Choose this project in Setup to prepare changes.</p>')+'<section id="archiveReview" aria-live="polite"></section>'
  const out=$('#archiveReview')
  const request=async(action,options={})=>{
   if(!out.isConnected||key!==projectId)throw Error('Reopen this project.')
   const data=await call('archive_'+action,options)
   if(!out.isConnected||key!==projectId)throw Error('Project changed. Reopen saved plans.')
   return data
  }
  on('arcBack',()=>draw('Improvements'))
  on('arcAudit',async()=>{const v=await request('audit',{preview:true});out.innerHTML='<p>'+esc(v.message)+'</p>'+(v.issues?'<p>'+v.matchingMetadata+' file records matched. '+v.issues.length+' discrepancies.</p>'+detail('Audit results',pre(v)):'')})
  on('arcHistory',async()=>{
   const rows=await request('history')
   out.innerHTML=rows.map((r,i)=>btn('arcRow'+i,esc(r.status+'  '+r.moves[0][0]+'  '+r.when))).join('')||'<p>No plans saved yet.</p>'
   rows.forEach((r,i)=>on('arcRow'+i,()=>review(r)))
  })
  on('arcScan',async()=>{
   const v=await request('scan',{preview:true})
   out.innerHTML='<p>Keep '+esc(v.active)+' active. Check that each selection is no longer needed before moving it.</p>'+v.candidates.map((r,i)=>'<label class="archiveChoice"><input type="checkbox" value="'+i+'">'+esc(r.source)+'</label>').join('')+(live?'<label>Other project-relative path<input id="arcPath"></label><label>Archive folder<select id="arcKind">'+['Studies','Builds','Workspaces','Deliveries','Logs'].map(x=>'<option>'+x+'</option>').join('')+'</select></label>'+btn('arcPlan','Preview moves'):'')
   on('arcPlan',async()=>{
    const items=Array.from(out.querySelectorAll('input:checked'),e=>{const {source,category}=v.candidates[e.value];return {source,category}})
    if($('#arcPath').value.trim())items.push({source:$('#arcPath').value.trim(),category:$('#arcKind').value})
    review(await request('plan',{items}))
   })
  })
  function review(r){
   const args={id:r.id,digest:r.digest,root:r.root}
   const pairs=rows=>rows.map(([a,b])=>'<p><code>'+esc(a)+' → '+esc(b)+'</code></p>').join('')
   out.innerHTML='<h3>'+esc(r.status||'Preview')+'</h3>'+pre(r.root)+pairs(r.moves)+(r.park.length?detail('Disable archived launch files',pairs(r.park)):'')+
    '<p>'+esc(r.limits)+'</p>'+list(r.blocked)+(r.references.length?detail('Affected references',pre(r.references)):'')+
    detail('Recovery and reverse moves',pre(r.recovery||'Archive/Recovery/Studio-'+(r.id||'plan ID'))+pairs(r.rollback)+list(r.backup))+
    detail('Plan identity',pre(r.digest))+(r.verified?'<p>Verified against disk.</p>':'')+(r.error?pre(r.error):'')
   function action(op,title,confirm=false){
    out.insertAdjacentHTML('beforeend',btn('archive_'+op,title))
    on('archive_'+op,async()=>review(await request(op,op==='submit'?{items:r.items,digest:r.digest}:{...args,confirmed:confirm})))
   }
   if(!r.status&&!r.blocked.length)action('submit','Save for review')
   if(r.status==='Awaiting approval')action('approve','Approve these moves',true)
   if(r.status==='Approved')action('apply','Move approved files')
   if(['Approved','Awaiting approval'].includes(r.status))action('cancel','Cancel plan',true)
   if(['Applied','Restored'].includes(r.status))action('verify','Verify files')
   if(['Applied','Restore failed and rolled back'].includes(r.status))action('restore','Restore original locations',true)
  }
 }
 function optionsView(){
  const p=scan?.plan
  if(!p||mode()==='Detailed')return plan()
  const previews=state.alternatives||{}
  const choices=[
   ['Keep the files where they are','Recommended while progress protection and release checks are open. The files stay spread across Gameplay.'],
   ['Group the related files','Find the story, route and construction together. The test walkthrough stays with the game.'],
   ['Separate the walkthrough','Keep six game files together and put the test walk in development tools. Check both development and release builds.']]
  const box=$('#archBody')
  let index=['Keep','Defer'].includes(state.decisions.structure)?0:state.decisions.walk==='Together'?1:state.decisions.walk==='Development'?2:0,folder=state.decisions.destination||'Gameplay'
  const preset=Guided.takeLayout(key)
  if(preset){index=preset.index;folder=preset.folder}
  function paint(){
   const selected=index===0?null:previews[folder+(index===1?'Together':'Development')]
   const moves=Object.entries(selected?.moves||{}),edits=selected?.includes||[]
   box.innerHTML='<h2>Organize related files</h2><p>Seven files work together. Compare what changes before choosing a location.</p><div class="choices16">'+choices.map(([title,hint],i)=>'<button id="opt'+i+'" aria-pressed="'+(i===index)+'"><b>'+esc(title)+'</b><span>'+esc(hint)+'</span></button>').join('')+'</div>'+
   (index?'<div class="row"><span>Preview under</span>'+['Gameplay','Narrative'].map(n=>'<button id="folder'+n+'" aria-pressed="'+(n===folder)+'">'+n+'</button>').join('')+'</div>':'')+
   '<dl class="impacts16">'+[['Files moved',moves.length],['Code links to change',edits.length],['Old references to review',index?p.refs.length:0]].map(([k,v])=>'<div><dt>'+k+'</dt><dd>'+v+'</dd></div>').join('')+'</dl>'+
   (p.stale.length?'<p>Source changed. The old proposal needs another review.</p>':'')+
   detail(index?'Review file destinations':'See the current files',files(index?moves.map(([a,b])=>[a,'→',b]):p.operations.filter(r=>r.Operation==='Move').map(r=>r['Current path'])))+
   detail('Affected code',edits.length?files(edits.map(([a,l,b])=>[a+':'+l,'→',b])):'<p>No code changes. No historical paths need updating.</p>')+
   detail('Recovery and checks','<p>'+esc(selected?selected.recovery+' '+selected.verify:'No files change. The decision stays in project history and can be revisited.')+'</p>')+
   '<p>'+esc(state.decisions.structure?'Recorded decision — '+state.decisions.structure:'Preview only. No project files will move.')+'</p><div class="row">'+(live?btn('acceptOpt',index?'Save preferred layout':'Keep current layout','primary')+btn('deferOpt','Decide later'):btn('optSetup','Choose projects to save'))+btn('showManifest','Review all references')+'</div>'
   choices.forEach((v,i)=>on('opt'+i,()=>{index=i;paint()}))
   for(const n of ['Gameplay','Narrative'])on('folder'+n,()=>{folder=n;paint()})
   $('#showManifest').insertAdjacentHTML('afterend',btn('job18','Prepare guide or manifest'))
   on('job18',()=>Guided.open('group',key,mode()))
   on('showManifest',()=>{plan();scrollTo(0,0)});on('optSetup',()=>settings('home',2))
   const decide=async choice=>{await call('architecture_review',{op:'structure',choice,revision:state.revision,stamp:scan.stamp});await open(key,'Improvements');toast('Preference recorded. No files changed.')}
   on('acceptOpt',()=>decide(index?folder+(index===1?' together':' with separate walkthrough'):'Keep'))
   on('deferOpt',()=>decide('Defer'))
  }
  paint()
 }

 function evidence(){
  if(!scan){$('#archBody').innerHTML='<p>Inspect the project to see source evidence.</p>';return}
  $('#archBody').innerHTML='<div class="arcGrid"><div>'+scan.findings.map((f,i)=>'<section class="arcFinding"><strong>'+esc(f.status)+'</strong><h2>'+esc(f.title)+'</h2><p>'+esc(f.why)+'</p><p>'+esc(f.system==='Travel'?'Check for inconsistent rules before changing responsibilities.':f.next)+'</p>'+detail('References',files(f.refs))+btn('explore'+i,'Review '+f.system.toLowerCase())+'</section>').join('')+'</div><section><h2>What was checked</h2>'+detail('Inspection methods',list(Object.entries(scan.methods).map(([k,v])=>k+' — '+v)))+'<p>'+scan.syntax.length+' files parsed. '+scan.syntax.filter(x=>x.partial).length+' contain syntax the parser could only partly read.</p><select id="arcMethod" aria-label="Evidence type">'+opts(['Source','Declarations','Calls','Dependencies','Asset paths','Configuration','Tests','Local paths','Skipped files'],new URL(location.href).searchParams.get('method')||'Source')+'</select><div id="evidenceSearch"></div></section></div>'
  scan.findings.forEach((f,i)=>on('explore'+i,()=>showTopic(f.system)))
  let limit=12
  function render(){
   const method=val('arcMethod')
   const rows=({'Source':Object.entries(scan.files).map(([n,v])=>[n,v.lines+' lines']),'Dependencies':scan.links,'Asset paths':scan.assets,'Tests':scan.tests,'Configuration':scan.config,'Local paths':scan.paths,'Skipped files':scan.skipped})[method]||scan.syntax.flatMap(d=>d.facts.filter(f=>method==='Calls'?f.kind==='call':['function','type'].includes(f.kind)).map(f=>[d.path+':'+f.line,f.kind,f.name,f.inside?'in '+f.inside:'',d.partial?'partial parse':'']))
   const result=rows.filter(r=>r.join(' ').toLowerCase().includes(search.toLowerCase()))
   $('#arcList').innerHTML='<p>'+result.length+' matches</p>'+files(result.slice(0,limit))+(result.length>limit?btn('arcMore','Show more'):'')
   on('arcMore',()=>{limit+=25;render()})
  }
  $('#arcMethod').onchange=()=>{limit=12;routeState({method:val('arcMethod')});render()}
  finder('Search paths and symbols',render)
  $('#evidenceSearch').append($('#arcSearch'),$('#arcList'))
 }
 function plan(){
  const p=scan?.plan
  if(!p){$('#archBody').innerHTML='<p>Choose a system to document the change, risks and verification.</p>'+btn('planTopic','Choose a system');on('planTopic',()=>draw('Library'));return}
  const options={structure:['Keep','Defer','Gameplay together','Narrative together','Gameplay with separate walkthrough','Narrative with separate walkthrough','Prepare isolated plan'],destination:['Gameplay','Narrative'],walk:['Together','Development']}
  const names={structure:'Decision',destination:'Sample Level folder',walk:'Walkthrough placement'}
  const last=state.events.slice().reverse().find(e=>e.plan&&e.stamp===scan.stamp)
  const moves=p.operations.filter(x=>x.Operation==='Move')
  $('#archBody').innerHTML='<div class="arcGrid"><section><h2>File grouping</h2><p>'+moves.length+' proposed moves, '+(p.operations.length-moves.length)+' include changes and '+p.refs.length+' historical matches in the earlier review.</p><p>A single folder could help builders find the story and its level construction together. Keeping the current locations avoids changing script paths. The module, game assets and save identifiers stay in place.</p>'+list(p.conflicts)+detail('Review the original proposal',files(p.operations.map(x=>[x['Current path'],x.Line||'',x['Include after grouping']||x['Proposed path']])))+detail('Recovery and verification','<p>Verify restoration into a separate folder. Review each active script and build the isolated editor and game. Run tests with disposable profiles and check both packaged routes before requesting live approval.</p>')+(last?detail('Isolated plan',pre(last.plan)):'')+'</section><section class="arcFocus"><h2>Review decisions</h2>'+Object.entries(options).map(([k,v])=>'<label>'+names[k]+'<select id="'+k+'" '+(live?'':'disabled')+'><option value="">Unresolved</option>'+opts(v,state.decisions[k])+'</select></label>'+(live?btn('decide'+k,'Record '+names[k].toLowerCase()):'')).join('')+'<p>Planning only. No files will move.</p>'+(p.stale.length?'<p>Source changed since the proposal. Refresh the affected paths before planning.</p>':'')+'</section></div><h2>Classify references</h2><p>Preserve historical paths. Check active scripts individually. <span id="reviewed">'+Object.keys(state.choices).length+'</span> reviewed.</p>'
  $('#archBody').insertAdjacentHTML('afterbegin',btn('manifest18','Prepare a location guide or manifest'))
  on('manifest18',()=>Guided.open('group',key,mode()))
  async function decide(op,choice,index){const pos=scrollY;const lock=$('#archBody');lock.inert=true;try{await call('architecture_review',{op,choice,index,stamp:scan.stamp,revision:state.revision});await open(key,'Improvements');scrollTo(0,pos);toast('Decision saved.')}finally{lock.inert=false}}
  Object.keys(options).forEach(k=>on('decide'+k,()=>decide(k,val(k))))
  const latest=state.events.at(-1)
  if(live&&latest?.plan&&latest.stamp===scan.stamp){
   $('#archBody').insertAdjacentHTML('beforeend',btn('stage16','Review isolated rehearsal'))
   on('stage16',()=>{dialog('<h2>Apply to a separate source copy?</h2><p>Make an original, a candidate and a verified restore in Studio. Only the source copies change. Editor, packaging and game behavior still need checks.</p>'+pre(latest.plan)+btn('goStage','Apply to source copy','primary'))
    on('goStage',async()=>{const r=await call('architecture_review',{op:'rehearsal',choice:'Apply to isolated source copy',revision:state.revision,stamp:scan.stamp,confirmed:true});modal.close();await open(key,'Improvements');toast('Rehearsal saved. '+r.record.result.links+' local links verified.')})})
  }
  if(latest?.result)$('#archBody').insertAdjacentHTML('beforeend',detail('Source rehearsal result',pre(latest.result)))
  let count=10
  function render(){
   const rows=p.refs.map((s,i)=>[s,i]).filter(([s])=>s.toLowerCase().includes(search.toLowerCase()))
   $('#arcList').innerHTML=rows.slice(0,count).map(([s,i])=>'<div class="refLine"><code>'+esc(s)+'</code><select aria-label="Classification '+(i+1)+'" id="class'+i+'" '+(live?'':'disabled')+'><option value="">Unreviewed</option>'+opts(['Historical','Active automation','Generated','Unknown','Investigate'],state.choices[i])+'</select></div>').join('')+(rows.length>count?btn('moreRefs','Show more'):'')
   on('moreRefs',()=>{count+=20;render()})
   rows.slice(0,count).forEach(([s,i])=>$('#class'+i).onchange=async e=>{const el=e.target;el.disabled=true;try{const r=await call('architecture_review',{op:'classify',choice:el.value,index:i,stamp:scan.stamp,revision:state.revision});state.revision=r.entry;state.choices[i]=el.value;$('#reviewed').textContent=Object.keys(state.choices).length;toast('Classification saved.')}catch(err){el.value=state.choices[i]||'';error(err)}finally{el.disabled=false}})
  }
  finder('Find a script or file',render)
  if(live){
   $('#arcSearch').insertAdjacentHTML('afterend',btn('batch18','Classify filtered matches')+btn('triage21','Group by likely use'))
   on('triage21',async()=>{
    const stamp=scan.stamp,game=key,rev=state.revision
    const report=await call('architecture',{section:'reference_review',stamp})
    if(key!==game||scan.stamp!==stamp||state.revision!==rev)throw Error('Reopen the current proposal.')
    const groups=['Historical','Script','Generated','Investigate'].map(kind=>[kind,report.rows.filter(x=>x.candidate===kind)]).filter(x=>x[1].length)
    dialog('<h2>'+report.rows.length+' references</h2><p>Suggestions only. Review the evidence before confirming. Script matches need an active caller. Previously reviewed rows stay unchanged.</p>'+groups.map(([kind,rows],j)=>detail(kind+' · '+rows.length,rows.map(r=>'<label><input type="checkbox" id="tri'+r.index+'" '+(r.decision?'disabled':kind==='Historical'?'checked':'')+'> #'+(r.index+1)+' '+esc(r.decision||r.reason)+'</label>'+pre(r.original)).join('')+(kind==='Historical'||kind==='Generated'?btn('confirmGroup'+j,'Record selected as '+kind):''))).join('')+btn('exportRefs21','Export complete register'))
    on('exportRefs21',()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));a.download='reference-review.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)})
    groups.forEach(([kind,rows],j)=>on('confirmGroup'+j,async()=>{
     const indexes=rows.filter(x=>!x.decision&&$('#tri'+x.index).checked).map(x=>x.index)
     if(!indexes.length)throw Error('Select matching rows first.')
     if(key!==game||scan.stamp!==stamp||state.revision!==rev)throw Error('Review the new proposal first.')
     const updated=await call('architecture',{section:'reference_review',stamp})
     if(indexes.some(i=>updated.rows[i]?.sha256!==report.rows[i].sha256||updated.rows[i]?.candidate!==kind))throw Error('Source changed. Group again.')
     await call('architecture_review',{op:'classify',choice:kind,indexes,support:rows[0].reason,stamp,revision:rev})
     modal.close();await open(game,'Improvements')
    }))
   })
   on('batch18',()=>{
    const hits=p.refs.map((s,i)=>[s,i]).filter(([s])=>search.trim()&&s.toLowerCase().includes(search.trim().toLowerCase()))
    if(!hits.length)return toast('Filter by a shared file or directory first.')
    dialog('<h2>Review matching references</h2><p>Uncheck exceptions. Earlier classifications stay unchecked.</p><label>Classification<select id="kind18">'+opts(['Unknown','Historical','Active automation','Generated'],'Unknown')+'</select></label>'+field('support18','Why these matches belong together')+hits.map(([s,i])=>'<label><input type="checkbox" id="include18_'+i+'" '+(state.choices[i]?'':'checked')+'>'+esc(s)+'</label>').join('')+btn('apply18','Save selected classifications'))
    on('apply18',async()=>{
     const indexes=hits.map(x=>x[1]).filter(i=>$('#include18_'+i).checked)
     await call('architecture_review',{op:'classify',choice:val('kind18'),indexes,support:val('support18'),stamp:scan.stamp,revision:state.revision})
     modal.close();await open(key,'Improvements');plan()
    })
   })
  }
 }
 return {open,choose,entry,clearPreview}
})()

