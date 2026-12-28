const $=s=>document.querySelector(s), all=s=>[...document.querySelectorAll(s)], view=$('#view'), modal=$('#modal'), article=$('article')
const token=location.hash.slice(1)||sessionStorage.token, query=new URLSearchParams(location.search)
sessionStorage.token=token
let project=query.get('project')||'', task=+query.get('task'),page=query.has('task')?'review':'home',data,projects,selected=0,passId=0,timeout
history.replaceState(null,'',location.pathname+location.search)
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const pre=x=>'<pre>'+esc(typeof x=='string'?x:JSON.stringify(x,null,2))+'</pre>'
const btn=(id,label,cls='')=>'<button type="button" id="'+id+'" class="'+cls+'">'+esc(label)+'</button>'
const label=(text,c='')=>'<span class="pill '+c+'">'+esc(text)+'</span>'
const detail=(name,body)=>'<details><summary>'+name+'</summary>'+body+'</details>'
const anchor=(url,name)=>url?'<a target="_blank" rel="noreferrer" href="'+url+'?'+token+'">'+esc(name)+' ↗</a>':esc(name)
const field=(id,name,val='',area=false)=>'<label>'+esc(name)+(area?'<textarea id="'+id+'">'+esc(val)+'</textarea>':'<input id="'+id+'" value="'+esc(val)+'">')+'</label>'
const val=id=>$('#'+id).value
const formFields=entries=>entries.map(x=>field(...x)).join('')
function toast(s){clearTimeout(timeout);$('#toast').hidden=false;$('#toast').textContent=s;timeout=setTimeout(()=>$('#toast').hidden=true,5500)}
function dialog(html){article.oninput=null;article.innerHTML=html+'<p role="alert" id="err"></p>';if(!modal.open)modal.showModal()}
$('.close').onclick=()=>modal.close()
async function api(op,args={}){let res=await fetch('/api',{method:'POST',headers:{'X-Owner':token,'Content-Type':'application/json'},body:JSON.stringify({project,task,op,...args})});let v=await res.json();if(!res.ok)throw Error(v.error);return v}
function error(e){if(modal.open)$('#err').textContent=e.message;else toast(e.message)}
function on(id,fn){let el=$('#'+id);if(el)el.onclick=async()=>{el.disabled=true;try{await fn()}catch(e){error(e)}finally{el.disabled=false}}}
async function init(){await loadWorkspace();$('#projects').innerHTML=Object.entries(projects).map(([k,n])=>'<option value="'+esc(k)+'">'+esc(n)+'</option>').join('');$('#projects').value=project;await render()}
$('#projects').onchange=e=>openGame(e.target.value,page)
all('nav button').forEach(b=>b.onclick=()=>navigate(b.dataset.page))
async function render(){
 if(await frontRender())return
 
 if(page=='home')return home();if(page=='health')return health();
 view.innerHTML='<section class="reviewWait" role="status"><h1>'+esc(projects[project])+'</h1><p>Checking the files and review history…</p><div></div></section>'
 if(page=='setup')return setup()
 if(page=='corrections')return corrections()
 const requestPage=lastPage;let list=(await api('tasks')).tasks;if(requestPage!==lastPage)return
 if(!list.some(x=>x.task==task))task=list[0]?.task||0
 if(query.get('view')){resumeMode=query.get('view');query.delete('view')};if(!query.has('panel'))changeURL()
 if(!task){view.innerHTML='<h1>'+esc(projects[project])+'</h1><p>No production tasks yet. Start with what the player should experience.</p>'+btn('start','Start a task','primary');on('start',start);return}
 const stamp=lastPage, targetTask=task;const loaded=await api('review');if(stamp!==lastPage||page!=='review'||task!==targetTask)return;data=loaded
 if(query.get('task')==task&&query.get('pass')){passId=+query.get('pass');query.delete('pass')}
 const rows=data.records, original=rows[0], plan=rows.findLast(x=>x.type=='plan'), passes=rows.filter(x=>x.type=='pass'), pass=passes.find(x=>x.id==passId)||passes.at(-1), current=passes.at(-1), feedback=rows.filter(r=>r.type=='feedback'),wheel=project=='frontier'&&task==66
 let pair=rows.findLast(r=>r.comparison_pair&&r.target===pass?.id)
 let options=list.map(x=>'<option value="'+x.task+'" '+(task==x.task?'selected':'')+'>#'+x.task+' · '+esc(x.intent.slice(0,40))+'</option>').join('')
 let header='<div class="row between"><div><span class="eyebrow">'+esc(projects[project])+' &nbsp; / &nbsp; TASK '+task+'</span><h1>'+(wheel?'The wheel repair':esc(original.intent.slice(0,70)))+'</h1></div><div class="row">'+label(data.status=='presented capture ready for review'?'Awaiting your review':data.status)+'<select id="tasks" aria-label="Open task">'+options+'</select>'+btn('start','Start a task')+'</div></div>'
 let intent='<div class="pair"><section class="card brief"><span class="eyebrow">Your original direction · #'+task+'</span><div class="quote">'+esc(original.intent)+'</div></section><section class="card"><span class="eyebrow">Builder interpretation '+(plan?'· #'+plan.id:'')+'</span><p>'+esc(plan?plan.behavior+' '+plan.feedback:'No interpretation submitted yet.')+'</p>'+(plan?'<small>'+esc(plan.judge)+'</small>':'')+'</section></div>'
 let stage='<section class="stage"><div class="row between"><h2>Compare footage</h2><div class="row"><select id="passes" aria-label="Review pass">'+passes.map(p=>'<option value="'+p.id+'" '+(pass==p?'selected':'')+'>#'+p.id+' · '+esc(p.build)+'</option>').join('')+'</select><select id="which" aria-label="Candidate camera"></select></div></div><div id="media"></div></section>'
 let info='<section class="card"><span class="eyebrow">Next action</span><h2>'+esc(data.first)+'</h2><span class="eyebrow space">Builder observations</span><h2>'+(wheel?'What changed in the isolated build':'Current result')+'</h2>'+(wheel?'<p>The original shows the shutter rising and the pipe lighting up. The preview adds a receiving basin. The water starts at 2.05 seconds into the action, before the message at 4.45 seconds. The live campaign still advances at 3.2 seconds.</p><p>Compare two taps with one using the camera menu. The side angle makes the streams harder to separate. The character’s hands stay down.</p><p class="muted">Default Continue uses the game camera without scripted turns. Free play and speaker audibility remain open. The live campaign is unchanged.</p>':'')+'<p>'+esc(pass?.result||data.first)+'</p>'+(plan?detail('Proposed work and scope',pre(plan)):'')+'</section>'
 let timeline=rows.map(r=>'<div class="event"><small>#'+r.id+' · '+esc(r.type=='pass'&&r.historical?'Existing preview':r.type)+' · '+esc(r.created)+' UTC</small><p>'+esc(r.lesson||r.behavior||r.intent||r.words||r.result||r.reason||r.file?.path)+'</p>'+esc(r.why)+(r.file?anchor(r.file.url,r.source||r.file.path)+(r.line?' · line '+r.line:''):'')+(r.type=='feedback'?pre({pass:r.target,moment:r.moment,keep:r.keep,missed:r.reject,next:r.next,accepted:!!r.accepted}):'')+'</div>').join('')
 let checks=pass?'<section class="card"><span class="eyebrow">Technical checks</span><h2>'+esc(pass.build)+'</h2><p>'+esc(pass.scene)+' · '+esc(pass.settings)+' · '+esc(pass.mode)+'</p><p>'+esc(pass.review)+'</p>'+(wheel?'<p>Fresh default Continue captures #82 show two taps running at 2.082 seconds of game time, 2.4 seconds before confirmation. Both builds saved stage 7 once. Checkpoint interruption and reload passed headlessly. Spring return passed offscreen. See evidence #75–79.</p>':'')+'<p>Open checks · '+esc((pass.checks||[]).join(' · ')||'None recorded')+'</p>'+detail('Build identity and changed files',pre({binary:pass.binary,launch:pass.launch,changes:pass.changes}))+'</section>':''
 let form='<section class="card"><span class="eyebrow">Owner review</span>'
 if(pass&&pass===current&&data.status!='owner review'){
 form+='<h2>Direct the next pass</h2><div id="target"></div>'+formFields([['keep','What worked'],['reject','What missed'],['words','What do you want next?','',true]])+btn('save','Save feedback','primary')+' '+btn('accept','Accept this pass')+'<p class="muted space">Accepting a pass leaves your live files unchanged.</p>'
 }else if(data.status=='owner review'){form+='<h2>Review the proposal</h2>'+pre(plan)+field('reason','Decision reason')+btn('approve','Approve direction','primary')+' '+btn('decline','Reject')}
 else form+='<p>'+esc(pass?'Choose the latest pass to give feedback.':data.first)+'</p>'
 form+='</section>'
 view.innerHTML=header+intent+(pass?stage:'')+'<div class="grid"><div>'+info+'<section class="card"><h2>Work history</h2>'+timeline+'</section>'+detail('Full builder brief',pre(data.brief))+'</div><div>'+form+checks+'<section class="card"><h2>Owner decisions</h2>'+ (rows.filter(r=>['decision','feedback'].includes(r.type)).map(r=>'<p>#'+r.id+' · '+esc(r.verdict||(r.accepted?'Accepted':'Feedback'))+' · '+esc(r.reason||r.words)+'</p>').join('')||'<p>No owner decision recorded.</p>')+'</section><section class="card"><h2>Original files and evidence</h2><div id="assets"></div></section></div></div>'
 if(pass)focusReview({original,pass,plan,header,intent,stage,info,timeline,form,checks,wheel,rows})
 if(task&&$('#start')){
  $('#start').insertAdjacentHTML('afterend',btn('reviewJob','Review delivery'))
  on('reviewJob',()=>Guided.open('review/'+task,project))
 }
 Craft.button($('#start'),task)
 on('start',start)
 $('#tasks').onchange=e=>{task=+e.target.value;selected=passId=0;render().catch(error)}
 if(pass){
 $('#passes').onchange=e=>{passId=+e.target.value;selected=0;render().catch(error)}
 let picker=$('#which')
 picker.innerHTML=(pair?'<option value="default">Default Continue (silent)</option>':'')+pass.artifacts.map((a,i)=>'<option value="'+i+'">'+esc(wheel&&pass.id==81?['Rear · two taps','Side · two taps','Single tap · muted','Rear · muted'][i]:a.path.split(/[\\/]/).pop())+'</option>').join('')||'<option>No capture</option>'
 picker.selectedIndex=selected
 if(query.get('task')==task&&query.has('camera')){let index=[...picker.options].findIndex(o=>o.value===query.get('camera'));if(index>=0)picker.selectedIndex=index;query.delete('camera')}
 let update=()=>{selected=Math.max(0,picker.selectedIndex);let normal=!!pair&&selected===0;media(normal?pair.artifacts[0]:original.refs[0],normal?pair.artifacts[1]:pass.artifacts[selected-(pair?1:0)],wheel&&pass.id==81,pass,normal)}
 picker.onchange=update;update()
 }
 if(pass)wireReview()
 let links=[]
 for(let r of rows)for(let g of ['refs','artifacts','changes'])for(let [i,x] of (r[g]||[]).entries()){
 let id='link'+links.length
 links.push([id,r.id,g,i])
 let name=x.path.split(/[\\/]/).pop()
 $('#assets').insertAdjacentHTML('beforeend','<div class="list">'+(name.endsWith('.exe')?esc(name):anchor(x.url,name))+'<br><small>'+esc(x.note||x.look||x.now)+' '+esc(x.moment)+'</small>'+(!x.url?'<p class="warn">'+esc(x.now)+' · '+esc(x.path)+'</p>'+btn(id,'Relink original'):'')+'</div>')
 }
 for(let [id,target,group,index] of links)on(id,async()=>{let path=await api('pick');if(path){await api('relink',{target,group,index,path});await render()}})
 for(let accepted of [false,true])on(accepted?'accept':'save',async()=>{
 let words=val('words').trim();if(words&&reviewRegion)words+='\n'+reviewRegion
 if(!words&&!accepted)throw Error('Describe the change you want next.')
 if(accepted&&!confirm('Record your acceptance of pass #'+pass.id+'? This leaves live files unchanged.'))return
 let x=await api('feedback',{target:pass.id,comparison:pair&&selected===0?pair.id:null,artifact:pair&&selected===0?2:pass.artifacts.length?selected+(pair?0:1):null,moment:$('#moment')?.value||'',keep:val('keep'),reject:val('reject'),words:words||'Accepted this pass.',next:accepted?'No further change requested.':words,accepted})
 await render();toast('Saved to task #'+task+' · entry #'+x.id)
 })
 for(let verdict of ['approve','reject'])on(verdict=='approve'?'approve':'decline',async()=>{let ack_change=!!plan.delta&&confirm('Change direction? '+plan.delta);if(plan.delta&&!ack_change&&verdict=='approve')return;await api('decide',{proposal:plan.id,verdict,reason:val('reason'),ack_change});await render()})
}
function media(a,b,wheel,pass,normal){
 const side=wheel&&b?.sha256==='6241a132a82fc2a84eba6d00057eccaa54c97be48a1ec1be008c0e9ec0ed9db9'
 normal=normal&&a?.sha256==='c7a2e30f9ef28461e5b1f83637d24499f9db9df0fdc7f1d5818e6bfa1ea09c9a'&&b?.sha256==='e34236e84f0df9e6896349172068df9f19091acf732cd5de514ecc63cce22653'
 const showLaunch=wheel
 wheel=normal||side
 function frame(x,id,title,time){
 let asset=!x?.url?'<p class="warn">No matching file. Check evidence below.</p>':/\.(mp4|webm)$/i.test(x.path)?'<video playsinline preload="auto" id="'+id+'" controls src="'+x.url+'?'+token+'"></video>':/\.(jpg|png|jpeg|webp|gif)$/i.test(x.path)?'<img alt="'+title+'" src="'+x.url+'?'+token+'">':anchor(x.url,'Open file')
 return '<div><div class="screen"><div class="caption"><b>'+title+'</b>'+anchor(x?.url,x?.url?'Open':'Missing')+'</div>'+asset+'</div><div class="muted space">'+esc(x?.note||x?.look||x?.path)+'</div></div>'
 }
 $('#media').innerHTML='<div class="compare">'+frame(a,'before',normal?'Baseline · '+a.build:'Original reference')+frame(b,'after',normal?'Candidate · '+b.build:pass.historical?'Isolated candidate':'Current pass')+'</div><div class="bar row between"><div class="row">'+btn('pair','Play together','play')+(wheel?btn('dry','Before flow')+btn('flow','Before message')+btn('reveal','Confirmation'):'')+'</div>'+(wheel?btn('launch','Play candidate'):'')+'</div>'+(wheel?'<small>Pause before the message. What did the wheel supply? &nbsp; · &nbsp; Default Continue is silent. Scripted rear and side runs use mixer audio where enabled.</small>':'')
 if(showLaunch&&!wheel)$('#media').insertAdjacentHTML('beforeend',btn('launch','Play candidate'))
 const left=$('#before'),right=$('#after')
 let target=$('#target')
 if(target)target.innerHTML=field('moment','Selected time',normal?'4.1 s':side?'5.5 s':'')+btn('stamp','Use playhead')
 on('stamp',()=>{$('#moment').value=right?right.currentTime.toFixed(2)+' s':''})
 reviewMedia(left,right,wheel,normal);
 function jump(l,r){for(let [v,n] of [[left,l],[right,r]])if(v){v.pause();v.currentTime=n}if($('#moment'))$('#moment').value=r+' s'}
 if(normal)jump(4.1,4.1);else if(side)jump(7,5.5)
 if(side){$('#dry').textContent='Taps dry 4.4 s';$('#flow').textContent='Flow visible 5.5 s';$('#reveal').textContent='Message 7.5 s'}
 on('dry',()=>normal?jump(2.4,2.4):jump(4.7,4.4));on('flow',()=>normal?jump(4.1,4.1):jump(7,5.5));on('reveal',()=>normal?jump(5.9,5.9):jump(8,7.5))
 on('pair',async()=>{let videos=[left,right].filter(Boolean);if(!videos.length)return
 if(videos.some(v=>!v.paused)){videos.forEach(v=>v.pause());$('#pair').textContent='Play together';return}
 if(!confirm('Have you paused both takes at the same event? Play together from these positions?'))return
 if(left)left.muted=true
 await Promise.all(videos.map(v=>v.play()));$('#pair').textContent='Pause both';videos.at(-1).onended=()=>{$('#pair').textContent='Play together';videos.forEach(v=>v.pause())}})
 on('launch',()=>{dialog('<h2>Play the isolated build</h2><p>New Journey can erase both checkpoints. Use this isolated preview only with disposable progress. Continue attempts to resume the preview.</p><p>Follow the opening. Press E twice at the door, then use the desk and gauge. Press E twice at the wheel. Watch the pipe to your right.</p><p>Choose a variant. Each has its own preview profile.</p>'+btn('two','Play two taps','primary')+' '+btn('one','Play single tap'))
 for(let single of [true,false])on(single?'one':'two',async()=>{let s=await api('launch',{single});modal.close();toast(s)})})
}


function start(){
 dialog('<h2>Start a production task</h2>'+field('intent','What should the player experience?','',true)+field('refs','Local reference files · one path per line','',true)+btn('browse','Choose a file')+field('note','Reference notes or timestamp')+btn('begin','Start task','primary'))
 on('browse',async()=>{let path=await api('pick');if(path)$('#refs').value=[val('refs'),path].filter(Boolean).join('\n')})
 on('begin',async()=>{page='review';task=await api('start',{intent:val('intent'),paths:val('refs').split('\n'),note:val('note')});modal.close();selected=passId=0;await render()})
}
async function setup(){
 const saved=project,s=await api('setup'),c=s.project
 if(saved!==project||page!=='setup')return
 const folders=Object.entries(s.map).map(([name,path])=>'<div class="folderRow"><b>'+esc(name)+'</b><code>'+esc(path||'Not confirmed')+'</code></div>').join('')
 view.innerHTML='<div class="row between"><h1>Project setup</h1>'+btn('checkNow','Directory notes','primary')+'</div><p>'+esc(c.title)+'<code>'+esc(s.root)+'</code></p><div class="desk"><section><h2>Folder map</h2><p>'+esc(c.owner_map?'These are your saved folder assignments.':'Check these detected paths against the build you use.')+'</p>'+folders+detail('References',pre(s.trace))+'</section><section class="setupActions"><h2>Tools and recovery</h2>'+actionRow('plugins','Engine plugins','Check the editor or set a project helper.')+actionRow('connections','Helper and profile','Choose how you work and what to share.')+actionRow('correct','Changes and backups','Inspect corrections or restore files.')+actionRow('discoverAll','Find other games')+'</section></div><h2>Builder instructions</h2>'+anchor(s.guide,'Open AGENTS.md')+detail('Instructions and commands',pre(s.instructions)+pre([...s.guidance,...s.commands].join('\\n')))+detail('Project details',pre(c)+pre(s.database))+'<div class="row">'+btn('new','Start a game')+btn('adopt','Bring in a game')+'</div>'
 on('checkNow',()=>openGame(project,'health'));on('new',()=>wizard('new'));on('adopt',()=>wizard('adopt'));on('correct',()=>navigate('corrections'))
}

function diff(x){return Object.entries(x||{}).map(([path,d])=>'<b>'+esc(path)+'</b><pre>'+d.split('\n').map(l=>'<span class="'+(l.startsWith('+')?'added':l.startsWith('-')?'removed':'')+'">'+esc(l)+'</span>').join('\n')+'</pre>').join('')}
async function corrections(){
 let d=await api('corrections')
 view.innerHTML='<div class="row between"><h1>Setup corrections</h1>'+btn('refreshChecks','Check setup','primary')+btn('map','Folder map & commands')+'</div><p>'+esc(d.root)+'</p><div class="grid"><div><section class="card"><h2>Applied changes</h2>'+d.history.map((h,i)=>detail(label(h.status.startsWith('post')?'Verified':h.status=='rolled back'?'Rolled back':'Applied · historical',h.status.startsWith('post')?'ok':'')+' '+esc(h.reason),'<p>'+esc(h.status)+'</p>'+diff(h.diffs)+pre({backup:h.backup,directories:h.directories,before:h.before,after:h.after,operations:h.operations})+(h.undo?btn('undo'+i,'Review rollback'):''))).join('')+(!d.history.length?'<p>No recorded repairs.</p>':'')+'</section><section class="card"><h2>Findings from inspection</h2>'+d.findings.map(x=>detail(label('Proposed')+' '+esc(x.id)+' · '+esc(x.status),'<p>'+esc(x.impact)+'</p>'+pre(x.path)+'<p>'+esc(x.evidence)+'</p><b>Proposed action</b><p>'+esc(x.correction)+'</p><b>Verify</b><p>'+esc(x.verify)+'</p>'+pre(d.trace.filter(t=>t[0].startsWith(x.path))))).join('')+detail('Reference inventory',pre(d.trace))+'</section></div><div><section class="card"><h2>Builder instructions</h2><p>Only the managed section is refreshed. Review the exact diff first.</p>'+(d.guide.diff?diff({'AGENTS.md':d.guide.diff}):label('No pending guide changes','ok'))+pre(d.guide.conflicts)+'<div class="space">'+btn('guide','Review guide update')+'</div></section><section class="card"><h2>Maintenance review</h2><p>Choose a Workbench repair specification to inspect its impact. Historical move groups remain locked.</p>'+btn('spec','Choose repair JSON')+'</section></div></div><section class="card"><h2>Reconciled proposals · '+d.items.length+' operations</h2>'+(d.packaging?detail('Packaging changes · live checks',pre(d.packaging)):'')+(project=='frontier'?'<p>Keep the seven files in place. Grouping them would require include edits and an isolated build. No broken path justifies the move.</p>':'')+anchor(d.plan,'Original reconciliation')+d.items.map(x=>detail(label(x.status=='manual'?'Blocked':x.status,'block')+' '+esc(x.from||x.path||x.description||x.id),'<p>'+esc(x.reason)+'</p>'+pre(x))).join('')+'</section>'
 on('refreshChecks',()=>openGame(project,'health'));on('map',()=>navigate('setup'))
 d.history.forEach((h,i)=>on('undo'+i,()=>{dialog('<h2>Restore prior files</h2><p>Restore from '+esc(h.backup)+'</p>'+pre({restore:h.before,removeOnlyIfEmpty:h.directories})+diff(h.diffs)+btn('confirmUndo','Restore this backup'));on('confirmUndo',async()=>{await api('rollback',{change:h.id});modal.close();await render();toast('Rollback saved')})}))
 on('guide',()=>repair({reason:'Reviewed managed builder instructions'}))
 on('spec',()=>{dialog('<h2>Preview a correction</h2><input type="file" id="specFile" accept=".json">'+btn('readSpec','Review changes'));on('readSpec',async()=>repair(JSON.parse(await $('#specFile').files[0].text())))})
}
async function repair(spec){
 let p=await api('repair',{spec})
 dialog('<h2>Review changes</h2>'+diff(p.diffs)+pre({root:p.root,operations:p.operations,directories:p.directories,manual:p.manual,issues:p.issues,after:p.after})+(p.manual.length||!p.complete?label('Blocked','block'):!Object.keys(p.diffs).length&&!p.directories.length?label('No changes','ok'):field('approval','Authorization and reason')+btn('ok','Approve and verify','primary')))
 on('ok',async()=>{let r=await api('repair',{spec,apply:p.review,approval:val('approval')});await render();dialog('<h2>Repair record</h2>'+pre(r))})
}



// Let the running service reuse this window without discarding a draft.
;(()=>{
 const client=crypto.randomUUID()
 let busy=false
 async function beat(){
  if(busy)return
  busy=true
  try{
   const {route}=await api('window21',{client})
   if(!route)return
   window.focus()
   if(route===location.pathname+location.search)return
   const target=new URL(route,location.origin)
   if(target.origin!==location.origin)return
   document.getElementById('routePrompt21')?.remove()
   const bar=document.createElement('section')
   bar.id='routePrompt21';bar.className='row';bar.setAttribute('role','status')
   bar.style.cssText='position:fixed;bottom:12px;left:4%;right:4%;background:#24272b;border:1px solid #efc66b;color:white;padding:14px;z-index:9999;flex-wrap:wrap'
   const open=document.createElement('button'),stay=document.createElement('button')
   open.textContent='Go to requested view';stay.textContent='Stay here'
   open.onclick=()=>{location.href=target.href}
   stay.onclick=()=>bar.remove()
   const label=target.searchParams.get('area')||target.searchParams.get('panel')||target.searchParams.get('inspect')||'project view'
   bar.append('Studio requested '+label+'. Save temporary work before switching. ',open,stay)
   document.body.append(bar)
  }catch{}finally{busy=false}
 }
 addEventListener('pageshow',beat)
 addEventListener('pagehide',()=>{fetch('/api',{method:'POST',keepalive:true,headers:{'Content-Type':'application/json','X-Owner':token},body:JSON.stringify({op:'window21',client,closing:true})}).catch(()=>{})})
 setInterval(beat,4000)
})()
