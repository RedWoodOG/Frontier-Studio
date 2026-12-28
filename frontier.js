let front
const fx=(action,options={})=>api('frontier',{action,options})
const styles=['Guided','Working','Detailed']
const opts=(items,x)=>items.map(s=>selectOption(s,s,x)).join('')
const strip=(tag,title,desc='')=>'<div class="lead"><h1>'+esc(title)+'</h1>'+(desc?'<p>'+esc(desc)+'</p>':'')+'</div>'
const line=(id,title,body,mark='↗')=>'<button class="route" id="'+id+'"><b>'+esc(title)+'</b><span>'+esc(body)+'</span><i>'+'›'+'</i></button>'
const level=()=>((page==='review'&&front.levels[project+'/'+task])||front.levels[project]||front.level)
function setDepth(){
 profile.style=level()
 $('#depth').textContent=level()+' ⌄'
 document.body.dataset.mode=level()
}
function depth(){
 if(!front.complete||!project)return settings('home')
 dialog('<h2>How much should I show?</h2><p>One history, with a different amount of context. Your approvals stay the same.</p><label>Apply to<select id="scope">'+(page==='review'&&task?'<option value="task">Task #'+task+'</option>':'')+'<option value="project">'+esc(projects[project])+'</option><option value="global">Studio default</option></select></label>'+styles.map((s,i)=>line('s'+i,s,['Focus on the next decision and why it matters.','See related decisions, paths and checks together.','Expand original data, references and technical evidence.'][i])).join('')+btn('inherit','Use parent setting'))
 const update=async style=>{await fx('level',{style,scope:val('scope'),task});modal.close();const was=page;await loadWorkspace();if(was==='architecture')return Architecture.open(project,new URL(location.href).searchParams.get('area'));await navigate(page)}
 styles.forEach((s,i)=>on('s'+i,()=>update(s)));on('inherit',()=>update('Inherit'))
 $('#scope').onchange=()=>$('#inherit').hidden=val('scope')==='global'
}
function connectionHTML(){
 return '<div class="two"><label>Helper<select id="client">'+opts(front.setup.client,front.connection.client||'Independent')+'</select></label><label>Connection<select id="route">'+opts(front.setup.route,front.connection.route||'Local')+'</select></label></div><div id="instructions"></div>'
}
function connectionEvents(){
 const refresh=()=>{
 let c=val('client'),r=val('route'),client=front.clients[c],args=[front.command,...front.args],cmd='& '+args.map(x=>"'"+x.replaceAll("'","''")+"'").join(' ')
 let stdio={mcpServers:{frontier:{command:front.command,args:[...front.args,'serve']}}}
 let message='<p>You can connect a helper later from Home.</p>'
 if(r!=='Local'){
 message='<p>'+esc(r==='CLI'?'Your helper runs Frontier commands from chat.':r==='MCP'?'Your helper calls Frontier tools directly from chat.':'Sign in with your helper, then add Frontier tools.')+'</p><p>'+esc(client?(client.installed?'Command line app found':'Command line app unavailable')+'. '+client.registration:'Use a compatible client')+'</p>'
 if(r==='OAuth + MCP')message+='<p>Sign in through your client. Account sign-in is separate from the local MCP connection. Frontier never needs your account password.</p>'+(client?.installed&&c!=='Antigravity'?btn('login','Open '+c+' sign-in'):'<p>Use your client’s account sign-in. For remote servers, choose Authenticate in MCP settings.</p>')
 message+=r==='CLI'?detail('Show command',pre(cmd+' workspace status')):detail('Local server configuration',c==='Codex'?pre('[mcp_servers.frontier]\ncommand = '+JSON.stringify(front.command)+'\nargs = '+JSON.stringify([...front.args,'serve'])):pre(stdio))+(client?.installed&&c!=='Antigravity'&&client.registration.startsWith('Not found')?btn('register','Review MCP registration'):'<p>Use your client’s MCP settings. Reload tools after adding the server.</p>')
 message+=btn('copyChat','Copy setup request')+'<small> Paste into your agent to finish setup in chat.</small>'
 }
 $('#instructions').innerHTML=message
 on('login',()=>api('signIn',{client:c}))
 on('register',async()=>{
 let check=await api('register',{client:c})
 if(confirm('Back up the current user config and register Frontier?\n'+check.preview+'\n'+check.config)){
 let res=await api('register',{client:c,confirm:check.digest});front=await fx('status');refresh();$('#instructions').insertAdjacentHTML('beforeend','<p>'+esc(res.message)+'</p>')}
 })
 on('copyChat',async()=>{await navigator.clipboard.writeText('Help me set up Frontier locally with '+c+' via '+r+'. Run '+(r==='CLI'?cmd+' workspace status':'frontier_workspace with action status')+'. Show the exact games and paths, ask which to include, my preferred name, sharing and help level. Confirm before configure. Do not approve repairs. If MCP is unavailable use '+cmd+' workspace status. For CLI use workspace configure --input - with the confirmed JSON on stdin.');$('#copyChat').textContent='Copied'})
 }
 $('#client').onchange=()=>{$('#route').value=val('client')==='Independent'?'Local':val('client')==='Other'?'CLI':'MCP';refresh()}
 $('#route').onchange=()=>{if(val('route')==='Local')$('#client').value='Independent';else if(val('client')==='Independent')$('#client').value='Codex';refresh()}
 refresh()
}
async function chooseRoute(to){
 if(modal.open)modal.close()
 if(to==='guide')return guide()
 if(!front.complete)return to==='home'?navigate('home'):settings(to)
 if(to==='idea')return wizard('new')
 if(to==='bring')return wizard('adopt')
 if(to==='home')return navigate('home')
 if(!project){dialog('<h2>Choose a game first</h2>'+line('existing','Registered games','Choose the games in this workspace.')+line('addExisting','Bring in a game','Read an existing folder.')+line('addNew','Start a game','Begin with an idea.'));on('existing',()=>settings(to));on('addExisting',()=>wizard('adopt'));on('addNew',()=>wizard('new'));return}
 if(to==='recover')return recovery()
 await navigate(to)
}
function recovery(){
 let g=games[project],t=g.tasks[0]
 dialog('<span class="eyebrow">'+esc(g.name)+'</span><h2>What stopped you?</h2><p>'+esc(t?t.intent+' · '+t.state:g.milestone)+'</p>'+line('rmap','I lost the working copy','Inspect the saved project map and related folders.')+line('rcheck','I can’t reproduce it','Check instructions, build inputs and references.')+line('rwork','The result feels wrong','Review the previous result and request a revision.')+line('rdesign','The direction changed','Read earlier decisions and record a new one.'))
 Object.entries({rmap:'setup',rcheck:'health',rwork:'review',rdesign:'design'}).forEach(([id,to])=>on(id,()=>chooseRoute(to)))
}
function plugins(){
 let engine=games[project].adapter.toLowerCase(), saved=front.bindings[project]||{}
 dialog('<span class="eyebrow">Engine plugins / '+esc(games[project].name)+'</span><h2>Project tools</h2><label>Preferred builder<select id="projectClient">'+opts(["Studio default",...front.setup.client],saved.client||"Studio default")+'</select></label><label>Engine<select id="engineChoice">'+opts(['Unreal','Loop','Unity','Godot','Other','None'],saved.engine||(engine.includes('loop')?'Loop':engine.includes('unreal')?'Unreal':'Other'))+'</select></label><p id="plugHelp"></p><div class="two">'+field('port','127.0.0.1 · port')+field('endpoint','MCP path','/mcp')+'</div><label>Local bearer token if required<input type="password" autocomplete="off" id="secret"></label><p>Use a trusted editor endpoint. The token is used once and never saved. This checks MCP identity and available tools. Confirm the open project separately before editing.</p>'+btn('testBridge','Check local plugin')+' '+btn('saveTools','Save project tools','primary')+'<div id="bridgeResult"></div>')
 function hint(){let e=val('engineChoice');$('#port').value=e==='Unreal'?'8000':e==='Loop'?'8180':'';$('#plugHelp').textContent=({None:'Work without an editor plugin.',Unreal:'UE 5.9 · Check Unreal MCP in the editor settings. Experimental. Confirm the port and path.',Loop:'Open MCP settings in Loop, start its endpoint and use its local URL and token. Enable Follow MCP to watch.',Unity:'Use your Unity MCP package’s HTTP transport. Copy the local endpoint from its panel.',Godot:'Enable your chosen editor addon. For stdio only, configure the server directly in the builder.'})[e]||'Use a plugin supporting local Streamable HTTP. Configure stdio plugins in your agent.'}
 $('#engineChoice').onchange=hint;hint()
 if(saved.engine){$('#port').value=saved.port;$('#endpoint').value=saved.path}
 on('saveTools',async()=>{await fx('tools',{client:val('projectClient'),engine:val('engineChoice'),port:val('port'),path:val('endpoint'),confirmed:true});modal.close();const was=page;await loadWorkspace();if(was==='architecture')return Architecture.open(project,new URL(location.href).searchParams.get('area'));await navigate(page);toast('Project preferences saved. No engine settings changed.')})
 on('testBridge',async()=>{let secret=val('secret');$('#secret').value='';$('#bridgeResult').textContent='';let result=await fx('probe',{engine:val('engineChoice'),port:val('port'),path:val('endpoint'),secret});$('#bridgeResult').innerHTML=pre(result)})
}

const guideItems=[
 ['Where should this asset go?','Keep editable art separate from engine imports. Check the active project map and consumers before moving anything. Unreal assets need editor reference checks.','setup'],
 ['How do I make a character or bracer playable?','Confirm scale and attachment in the source model. Test the skeleton, raise, hold and interrupt animations. Import a separate candidate. Bind input, then check camera framing, readability and recovery in play.','work'],
 ['What changed or why did we abandon an idea?','Read the original direction, dated decisions and references. Preserve the old reason when adding a new decision.','design'],
 ['Which version can ship?','Identify the actual package and platform. Check clean installation, save migration, input, performance, recovery and distribution separately. A simulator cannot establish device acceptance.','builds'],
 ['What breaks if I reorganize a folder?','Scan for paths, packaging rules, instructions and links first. Preview operations, arrange recovery, and recheck engine references after any approved change.','health'],
 ['How do I explain the next revision?','Use a moment in the recording. Say what to keep, what feels wrong and what the player should notice instead.','review'],
 ['How do I start a game or choose an engine?','Define the first action and a finish condition. A small browser prototype is quick to share. Loop offers local authoring and previews. Unreal offers extensive 3D tools with a larger build and packaging burden. Check existing investment before migrating.','idea']]
async function guide(){
 const items=[...guideItems]
 if(project&&front.complete){
 const catalogue=await fx('system_library')
 for(const [name,info] of Object.entries(catalogue.topics))items.push([name,info.question+' '+info.example,'system',name])
 }
 if(project&&front.complete){
 const b=await fx('board')
 for(let t of b.game.tasks)items.push(['#'+t.id+' · '+t.intent,t.state,'review',t.id])
 for(let n of b.entries)items.push([n.title,n.text,n.frontier.toLowerCase()])
 }
 dialog('<span class="eyebrow">Production guide</span><h2>What do you need to do?</h2>'+btn("learnCraft","Craft & Construction","primary")+''+field('lookup','Search questions, tasks and records')+'<div id="matches"></div>')
 on('learnCraft',()=>{modal.close();return Craft.open()})
 function filter(){
 let q=val('lookup').toLowerCase().split(/\W+/).filter(x=>x.length>2&&!['the','and','how','what','can','for','this','you','should'].includes(x))
 let hits=items.map(([name,text,to,id],i)=>({name,text,to,id,i,rank:q.filter(x=>(name+' '+text).toLowerCase().includes(x)).length})).filter(x=>!q.length||x.rank).sort((a,b)=>b.rank-a.rank).slice(0,24)
 $('#matches').innerHTML=hits.map(x=>line('hit'+x.i,esc(x.name),esc(x.text.slice(0,360)))).join('')||'<p>Try “folder”, “version” or a word from a request.</p>'
 hits.forEach(x=>on('hit'+x.i,()=>{if(x.to==='system'){modal.close();routeState({system:x.id});return Architecture.open(project,'Systems')}if(x.id)task=x.id;return chooseRoute(x.to)}))
 }
 $('#lookup').oninput=filter;filter();$('#lookup').focus()
}
function note(area){
 dialog('<span class="eyebrow">'+esc(area)+' / '+esc(projects[project])+'</span><h2>'+({Design:'Record a direction',Work:'Leave a handoff',Builds:'Record a build'})[area]+'</h2>'+field('subject',area==='Builds'?'Version and target platform':'Title')+field('description',area==='Builds'?'What ran, what passed and what remains unverified':area==='Design'?'What must survive, what changed and why':'What worked, what is blocked and what to do next','',true)+field('attachment','Optional local file path · linked in place')+btn('browseNote','Choose file')+' '+btn('saveNote','Add to history','primary'))
 on('browseNote',async()=>{let path=await api('pick');if(path)$('#attachment').value=path})
 on('saveNote',async()=>{await fx('note',{area,title:val('subject'),text:val('description'),path:val('attachment')});modal.close();await navigate(page)})
}
async function board(){
 const key=project,area=page[0].toUpperCase()+page.slice(1),b=await fx('board')
 if(key!==project||area.toLowerCase()!==page)return
 const c=b.case,g=b.game,records=b.entries.filter(n=>n.frontier===area),work=page==='work',build=page==='builds'
 const main=work?'What needs your attention?':build?'What can safely go to players?':'What must survive each revision?'
 const help=work?'Open an assignment to compare its brief, evidence and feedback.':build?'Track the package, target and checks. Recording a build does not certify it.':'Keep original material and later decisions together.'
 const evidence=records.slice(0,5).map(r=>'<section class="card space"><small>#'+r.id+' · '+esc(r.date)+' UTC</small><h3>'+esc(r.title)+'</h3><p class="words">'+esc(recordText(r.text))+'</p><code>'+esc(r.path)+'</code></section>').join('')
 let tasksHTML=g.tasks.map(t=>line('go'+t.id,'#'+t.id+' · '+t.intent,t.state)).join('')
 let focus=work?tasksHTML||'<p>No assignments yet. Start with the player outcome.</p>':build?'<h2>Release checks</h2>'+line('pack','Check packaging inputs','Inspect project references and missing files. This does not run a build.')+line('verify','Review playable evidence','Inspect recorded passes, changes and checks.'): '<h2>Original project direction</h2><p class="words">'+esc(c.goal||c.experience||c.assignment||g.milestone)+'</p><p>'+esc(c.open_decision||c.endpoint)+'</p>'
 let info=c.boundary||c.scope
 view.innerHTML=strip(g.name+' / '+area,main,help)+'<div class="row">'+(work?btn('assign','Start a task','primary'):'')+btn('entry',build?'Record build':work?'Write handoff':'Add direction',work?'':'primary')+(g.tasks.length&&!build?btn('past','Review delivery'):'')+'</div><div class="desk space"><div><section class="card">'+focus+'</section><h2 class="space">'+area+' history</h2>'+(evidence||'<p>No records yet.</p>')+(records.length>5?btn('moreRecords','Show more'):'')+'</div><aside class="pad"><span class="eyebrow">'+esc(level())+'</span><h2>'+(build?'Acceptance criteria':'Current milestone')+'</h2><p>'+esc(build?(Array.isArray(c.acceptance)?c.acceptance.join(' '):c.acceptance):g.milestone)+'</p>'+(level()==='Guided'?detail('Scope',pre(info)):pre(info))+detail('Project record',pre(c))+btn('helpNow','Open guide')+'</aside></div>'
 if(work&&g.tasks.length){
  $('#assign').insertAdjacentHTML('afterend',btn('delivery18','Review latest delivery'))
  on('delivery18',()=>Guided.open('review/'+g.tasks[0].id,project))
 }
 let offset=5
 on('moreRecords',()=>{const more=$('#moreRecords');more.insertAdjacentHTML('beforebegin',records.slice(offset,offset+5).map(r=>'<section class="card space"><h3>'+esc(r.title)+'</h3><p class="words">'+esc(recordText(r.text))+'</p><code>'+esc(r.path)+'</code></section>').join(''));offset+=5;more.hidden=offset>=records.length})
 if(build&&project==='frontier')view.querySelector('h2')?.insertAdjacentHTML('beforebegin','<p class="warn">New Journey can erase previous checkpoints. Keep distribution on hold until cancellation, interruption and recovery pass on disposable profiles.</p>')
 if(work&&project==='frontier'){
  $('#entry').insertAdjacentHTML('afterend',btn('travel20','Plan travel'))
  on('travel20',()=>Guided.open('Travel',project))
 }
 if(!build) Craft.button($('#entry'));if(page==='design') designGuide()
 on('entry',()=>note(area));on('assign',start);on('helpNow',guide);on('pack',()=>navigate('health'));on('verify',()=>navigate('review'));on('past',()=>navigate('review'))
 g.tasks.forEach(t=>on('go'+t.id,()=>openGame(project,'review',t.id)))
}
async function frontRender(){
 if(!front)return false
 if(page!=='architecture')Architecture.clearPreview()
 setDepth()
 const dest=({health:'setup',corrections:'setup',review:'work'})[page]||page
 all('nav button').forEach(b=>{b.classList.toggle('active',b.dataset.page===dest);if(b.dataset.page===dest)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')})
 if(page==='architecture'){await Architecture.open(project);return true}
 if(page==='home'){await home();return true}
 if(!project||!front.complete){await chooseRoute(page);return true}
 if(['design','work','builds'].includes(page)){await board();if(["design","work","builds"].includes(page))Architecture.entry();return true}
 if(page==='setup'){await setup();if(page!=='setup')return true;Architecture.entry();on('plugins',plugins);on('connections',()=>settings('setup'));on('discoverAll',discover);return true}
 return false
}
new MutationObserver(()=>{if(!front)return
 if(page==='review'&&task)setDepth()
 if(level()==='Detailed')view.querySelectorAll('details:not([data-initial])').forEach(el=>{el.dataset.initial='1';el.open=true})
}).observe(view,{childList:true,subtree:true})
on('depth',depth);on('find',guide)
all('nav button').forEach(b=>b.onclick=()=>chooseRoute(b.dataset.page).catch(error))
document.addEventListener('keydown',e=>{if(e.ctrlKey&&e.key.toLowerCase()==='k'&&!modal.open){e.preventDefault();guide().catch(error)}})
// The last deferred script starts the workspace.
