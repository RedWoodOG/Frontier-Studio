// The project picker owns the binding. Never switch projects inside this dialog.
async function showContinuity(message='',notice=''){
 const id=project
 if(!id || !front.complete)return toast('Select a confirmed game in Setup.')
 const ask=(action,options={})=>api('frontier',{project:id,action:'continuity_'+action,options})
 const [h,d]=await Promise.all([ask('health'),ask('context',{message})])
 if(project!==id)return
 const clients={claude:'Claude Code',codex:'Codex',antigravity:'Antigravity'}
 const panel=c=>{
   const rows=h.clients[c], last=rows[0],sent=rows.find(x=>x.outcome==='returned'),g=h.grants[c]||{}
   const stale=sent&&sent.revision!==h.revision
   const missed=last?.outcome==='model attempt'&&!rows.some(r=>r.session===last.session&&r.at<=last.at&&last.at-r.at<120&&['returned','skipped'].includes(r.outcome))
   const fault=missed?'Missing matching callback':last?.outcome==='unavailable'?'Lookup failed':stale?'Revision changed':''
   return '<section><h3>'+clients[c]+'</h3><small>'+esc(g.read?id+' · '+(g.record?'Read and record':'Read only'):'Disconnected')+'</small><p class="cc-state">'+esc(fault||(!g.read?'Off':sent?sent.route==='direct'?'Direct fallback':'Coordinator':'Awaiting first turn'))+'</p>'+
    '<div>Selected · '+esc(sent?.ids||'Unknown')+'</div><div>Last event · '+(last?esc(clockText(last.at*1000)):'Unknown')+'</div><div>Returned · '+(sent?'r'+sent.revision:'Unknown')+' / r'+h.revision+'</div>'+
    '<p>'+btn('cc-'+c,g.read?'Disconnect':'Authorize reads')+' '+(g.read?btn('cc-write-'+c,g.record?'Read only':'Allow records'):'')+'</p></section>'
 }
 const fact=(a,b)=>'<div><small>'+a+'</small><div>'+esc(b||'No record yet')+'</div></div>'
 const w=d.latest_result
 modal.classList.add('continuity')
 dialog('<div class="cc"><small>CONTINUITY &nbsp; / &nbsp; '+esc(id)+' &nbsp; · &nbsp; r'+h.revision+'</small><h1>Continue your work</h1>'+
 '<div class="cc-summary">'+fact('Last reported result',w?.text)+fact('Evidence',w?[w.evidence,w.validity].filter(Boolean).join(' · '):'')+
 fact('Active work',d.task?.intent||d.objective)+fact('Editable source',d.editable)+fact('Next step',d.next)+'</div>'+
 '<div class="row"><h2>Assistant connections</h2>'+label(h.service.running?'Coordinator running':'Coordinator offline')+btn('cc-refresh','Refresh')+btn('cc-repair',h.service.running?'Restart coordinator':'Start coordinator')+btn('cc-test','Test reversal')+'</div>'+
 '<div role="status" class="cc-result">'+esc(notice)+'</div><div class="cc-grid">'+Object.keys(clients).map(panel).join('')+'</div>'+
 '<p>Returned means the adapter prepared context. Model input and use remain unknown. A disabled hook may leave no event. Check the time after sending a message.</p>'+
 '<details open><summary>Preview what may leave this PC</summary><div class="row">'+field('cc-query','Example message',message)+btn('cc-preview','Preview')+'</div>'+
 (d.skipped?'<p>Unrelated. No game context selected.</p>':(d.records||[]).map(r=>'<p><b>'+esc(r.subject)+' · '+esc(r.scope)+' · #'+r.id+'</b> '+esc(r.text)+'</p>').join('')+detail('Selected data',pre(d)))+'</details>'+
 '<details><summary>Correct a creator decision</summary><p>The same subject and scope replace an earlier continuity decision. Other locations keep their rules.</p>'+
 field('cc-sub','Subject')+field('cc-area','Scope','global')+field('cc-text','Decision','',true)+field('cc-why','Reason')+field('cc-no','Rejected alternative')+
 '<label><input type="checkbox" id="cc-critical"> Keep in every project brief</label><label><input type="checkbox" id="cc-withdraw"> Withdraw earlier advice</label>'+btn('cc-save','Record decision')+'</details></div>')
 modal.addEventListener('close',()=>modal.classList.remove('continuity'),{once:true})
 const refresh=note=>showContinuity(val('cc-query'),note)
 on('cc-preview',()=>refresh('Preview updated'))
 on('cc-refresh',()=>refresh('Checked current status'))
 on('cc-repair',async()=>{await ask('repair');await refresh('Coordinator restarted. Check client trust settings separately.')})
 on('cc-test',async()=>{const v=await ask('probe');await refresh((v.passed?'Passed. ':'Failed. ')+v.stage)})
 on('cc-save',async()=>{await ask('decide',{previous:h.revision,event:crypto.randomUUID(),subject:val('cc-sub'),scope:val('cc-area'),text:val('cc-text'),reason:val('cc-why'),rejected:val('cc-no'),critical:$('#cc-critical').checked,withdraw:$('#cc-withdraw').checked});await refresh('Creator decision recorded.')})
 for(const c of Object.keys(clients)){
   const g=h.grants[c]||{}
   async function change(read,record){
     if(read&&!confirm('Allow '+clients[c]+' to receive selected excerpts from '+h.root+'? Its model may run remotely.'+(record?' This also enables observation records.':'')))return
     await ask('grant',{client:c,read,record,confirmed:true});await refresh('Permission saved. Restart the client after installing its adapter.')
   }
   on('cc-'+c,()=>change(!g.read,false))
   on('cc-write-'+c,()=>change(true,!g.record))
 }
}
on('continuity',()=>showContinuity())
