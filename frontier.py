"""Shared, local Frontier workspace operations for desktop, CLI and stdio."""
import json, sqlite3, sys, shutil, subprocess, tomllib, re, http.client
from pathlib import Path
from contextlib import closing
import studio

BASE = Path(__file__).resolve().parent
LEVELS = ('Guided','Working','Detailed')
CLIENTS = {'Codex':'codex','Claude Code':'claude','Antigravity':'agy','Other':'','Independent':''}
ROUTES = ('Local','CLI','MCP','OAuth + MCP')
import craft
import architecture
import production_guide
import archive_ops
import continuity
OPS = continuity.OPS + archive_ops.OPS + production_guide.OPS + ["location_preview","location_apply","location_restore","production_index","brief_history","brief_snapshot"] + architecture.OPS + ["memory","remember","baseline"] + craft.OPS + ['status','configure','tools','level','board','note','probe','scan','scanResult','discover','new','adopt']
TOOL = dict(name='frontier_workspace',description='For permitted project continuity use continuity_bind, continuity_brief, continuity_context (message, active, since), continuity_lookup (id), continuity_health, continuity_diagnose or continuity_record (previous revision, event ID, subject, text, next, optional kind Lesson/Failed/Worked and attempt, evidence, source). All require options client (claude/codex/antigravity), session and root. No approvals. For current jobs use production_context and production_history with route equal to system name, group, review/<task ID> or new. production_preview takes route and draft. A builder may call production_ack after reading a handoff with exact route, id, source, previous revision, digest and builder name. No implementation permission. Read legacy brief_history for saved owner drafts, optionally filter by route. Drafts never authorize implementation. Use system_library for planning. system_proposal maps system and direction (method, failure, and return for Travel or remember for Persistence and recovery) to editable fields. Include direction in architecture_record. architecture reads the shared model, optionally section syntax, assets, links, files, config, tests, paths or plan with query, offset and limit. architecture_scan requires confirmed=true and exact root. architecture_record saves system, fields, answers and revision as a proposal. architecture_review classifies historical references. Read memory before work. Use remember with options kind (Decision, Failed, Needs work, Worked or Lesson), title, text, optional task and next. Results require attempt identifier and evidence. Only owners choose baselines. Use craft_library for offline procedures and study schema. craft_list and craft_open recover project studies, evidence and marked revision briefs. Start with status. Ask owner to choose games by exact ID and root, client, route and level. configure only after explicit confirmation. Never assume approval. board reads design, builds and work. new/adopt preview first. For new, use an absolute missing or empty folder under an existing parent. Apply with review digest and confirmed=true to create it. No repair permission implied.',inputSchema=dict(type='object',required=['action'],additionalProperties=False,properties=dict(action=dict(type='string',enum=OPS),project=dict(type='string'),options=dict(type='object',description='status returns the setup schema. For new/adopt use root and config, then approved preview token as apply. For note use area (Design, Work or Builds), title, text and optional path.'))))

TOOL['description']+=' Use archive_scan or archive_audit with preview=true for read-only inspection. archive_plan takes items of source (project relative), category (Builds, Studies, Logs, Deliveries or Workspaces). archive_submit requires same items and digest. Owner approves in Studio. archive_history lists plans. archive_apply and archive_verify require id and digest. Restore only from Studio.'
def client_info():
    out={}
    for name,command in CLIENTS.items():
        if not command: continue
        path=Path.home()/dict(Codex='.codex/config.toml',Antigravity='.gemini/config/mcp_config.json',**{'Claude Code':'.claude.json'})[name]
        state='Not found in user config'
        if path.is_file():
            try:
                raw=path.read_text('utf-8-sig')
                servers=tomllib.loads(raw).get('mcp_servers',{}) if name=='Codex' else json.loads(raw).get('mcpServers',{})
                for key,v in servers.items():
                    if str(BASE/'workbench.py') in v.get('args',[]):
                        state='Registered as '+key if v.get('enabled',True) else 'Disabled'
            except (ValueError,OSError,AttributeError,TypeError): state='Check client config'
        out[name]=dict(installed=bool(shutil.which(command)),registration=state)
    return out

def bridge(engine,port,path,secret=''):
    if engine not in ['Unreal','Loop','Unity','Godot','Other'] or not 1024<=int(port)<=65535 or not re.fullmatch('/[a-zA-Z0-9._/-]*',path):
        raise ValueError('Choose a local MCP port and path.')
    headers={'Content-Type':'application/json','Accept':'application/json, text/event-stream'}
    if secret:
        if '\r' in secret or '\n' in secret: raise ValueError('Invalid token')
        headers['Authorization']='Bearer '+secret
    def send(method,params,n=None):
        c=http.client.HTTPConnection('127.0.0.1',int(port),timeout=3)
        try:
            body=dict(jsonrpc='2.0',method=method,params=params)
            if n: body['id']=n
            c.request('POST',path,json.dumps(body),headers)
            res=c.getresponse()
            if not 200<=res.status<300: raise ValueError('Local MCP returned HTTP '+str(res.status))
            if not n:return
            if res.getheader('Mcp-Session-Id'): headers['Mcp-Session-Id']=res.getheader('Mcp-Session-Id')
            if 'text/event-stream' in res.getheader('Content-Type',''):
                for _ in range(32):
                    line=res.readline(2000000)
                    if line.startswith(b'data:'):
                        reply=json.loads(line[5:])
                        if reply.get('id')==n:break
                else:raise ValueError('No response to MCP request')
            else:reply=json.loads(res.read(2000000))
            if reply.get('id')!=n or 'result' not in reply: raise ValueError('MCP handshake failed')
            return reply['result']
        finally:c.close()
    x=send('initialize',dict(protocolVersion='2025-06-18',capabilities={},clientInfo=dict(name='Frontier',version='0.9')),1)
    headers['MCP-Protocol-Version']=x['protocolVersion']
    send('notifications/initialized',{})
    y=send('tools/list',{},2)
    return dict(server=x['serverInfo']['name'],tools=[t['name'] for t in y['tools']],more=bool(y.get('nextCursor')),projectVerified=False)

def run(file,action='status',project='',options=None,desktop=False):
    a={} if options is None else options
    if action not in OPS or not isinstance(a,dict):raise ValueError('Invalid workspace request')
    if action in continuity.OPS:return continuity.run(file,action,project,a,desktop)
    with closing(sqlite3.connect(file,timeout=20)) as db,db:
        if action=='system_library':return architecture.systems.library()
        if action=='craft_library':return craft.library()
        if action in ('craft_start','craft_capture','craft_feedback','craft_decide'): db.execute('begin immediate')
        if action in ('configure','level','note','tools','remember','baseline'):db.execute('begin immediate')
        if action in ('production_save','production_ack','location_apply','location_restore'):db.execute('begin immediate')
        p=studio.local(db,'profile',{})
        games=studio.library(db)
        link=studio.local(db,'connection',{})
        bindings=studio.local(db,"bindings",{})
        levels=studio.local(db,'levels',{})
        if action in production_guide.OPS:
            if a.get('route')=='new':
                return production_guide.run(db,'',dict(root=''),action,a,desktop)
            if project not in games:raise ValueError('Choose a registered project.')
            if not (link and p.get('when') and p.get('games',{}).get(project)==games[project]['root']):
                if action not in ('production_context','production_preview') or a.get('preview') is not True:raise ValueError('Confirm the project and root first.')
            return production_guide.run(db,project,games[project],action,a,desktop)
        if action=='status':
            exe=Path(sys.executable).with_name('python.exe')
            return dict(complete=bool(link and p.get('when')),bindings={k:v for k,v in bindings.items() if p.get("games",{}).get(k)==v.get("root")},selected=p.get('games',{}),registered={k:dict(root=g['root'],name=g['name'],adapter=g['adapter']) for k,g in games.items()},connection=link,levels=levels,clients=client_info(),level=p.get('style','Guided'),setup=dict(games='exact {id: root} map or {}',client=list(CLIENTS),route=ROUTES,style=LEVELS,confirmed=True,optional=['name','preferences','share']),command=str(exe if exe.exists() else sys.executable),args=[str(BASE/'workbench.py'),'--db',str(Path(file).resolve())],next='Confirm selections before configure. Ask before adding or removing projects. Use board with a selected project, then open_task.')
        if action=='configure':
            if a.get('confirmed') is not True or a.get('client') not in CLIENTS or a.get('route') not in ROUTES or a.get('style') not in LEVELS:raise ValueError('Confirm client, route and presentation first.')
            if (a['client']=='Independent')!=(a['route']=='Local'):raise ValueError('Choose Independent for local use, or select an agent connection.')
            if not isinstance(a.get('games'),dict) or any(k not in games or games[k]['root']!=v for k,v in a['games'].items()):raise ValueError('Check selected IDs and paths against status.')
            if 'share' in a and type(a['share'])!=bool:raise ValueError('Sharing requires a yes/no choice')
            p=dict(name='',brand='Frontier',preferences='',share=False)|p
            for key in ['name','brand','preferences','games','style','share']:
                if key in a:p[key]=a[key]
            if any(not isinstance(p[x],str) for x in ('name','brand','preferences')):raise ValueError('Use text for preferences')
            p['when']=studio.now()
            studio.store(db,'profile',p)
            link=dict(client=a['client'],route=a['route'],when=p['when'])
            studio.store(db,'connection',link)
            return dict(selected=p['games'],connection=link,complete=True)
        if action in ('archive_scan','archive_audit') and a.get('preview') is True and project in games:
            return archive_ops.run(db,project,games[project],action,a,desktop)
        if action in ('architecture','system_proposal') and a.get('section')!='reference_review' and a.get('preview') is True and project in games:
            return architecture.run(db,project,games[project],action,a,desktop)
        if not link or not p.get('when'):raise ValueError('Complete Frontier setup with configure first.')
        if action in ['scan','scanResult','discover','new','adopt']:
            import owner
            if Path(file).resolve()!=owner.DB.resolve():
                raise ValueError('Database mismatch')
            if a.get('apply') and a.get('confirmed') is not True:raise ValueError('Confirm this preview before applying.')
            return owner.invoke(project,dict(a,op=action))
        if project not in games or p['games'].get(project)!=games[project]['root']:raise ValueError('Select this project and confirm its root first.')
        g=games[project]
        if action in archive_ops.OPS:return archive_ops.run(db,project,g,action,a,desktop)
        if action.startswith('location_'):
            import location_guide
            return location_guide.run(db,project,g,action,a,desktop)
        if action=='production_index':
            jobs=[]
            for (body,) in db.execute("select body from studio where account=? and name like 'production/%'",(studio.account(),)):
                row=json.loads(body)[-1]
                if row['scope'][:2]==[project,g['root']]:
                    result=(row.get('draft',{}).get('returns') or [{}])[-1]
                    jobs.append(dict(route=row['scope'][2],revision=row['revision'],event=row['event'],when=row.get('when',''),
                                     result=result.get('label',''),next=result.get('next','')))
            jobs.sort(key=lambda j:j['when'],reverse=True)
            accepted=architecture.model(db,project,g)['approved']
            return dict(jobs=jobs,accepted=[dict(system=k,entry=v['id'],text=v['fields'].get('requirements','')) for k,v in accepted.items()])
        if action in ('brief_history','brief_snapshot'):
            import datetime
            route=a.get('route')
            if route and route not in architecture.systems.TOPICS and not (project=='frontier' and route in ('travel','wheel','group')):
                raise ValueError('Unknown production brief')
            if action=='brief_snapshot':db.execute('begin immediate')
            name='briefs/'+json.dumps([project,g['root']])
            rows=studio.local(db,name,[])
            if action=='brief_snapshot':
                if not desktop or not route or a.get('confirmed') is not True:raise ValueError('Save snapshots in Studio.')
                fields={k:a.get(k,'') for k in ('brief','feedback','title','draft')}
                if any(not isinstance(v,str) or len(v)>100000 for v in fields.values()) or not fields['brief'].strip():raise ValueError('Check the draft length and contents.')
                if not isinstance(json.loads(fields['draft']),dict):raise ValueError('Invalid draft')
                head=next((r['id'] for r in reversed(rows) if r['route']==route),0)
                if head!=a.get('previous'):raise ValueError('A newer snapshot exists. Export your version before reloading.')
                rows.append(dict(id=len(rows)+1,route=route,previous=head,when=datetime.datetime.now(datetime.timezone.utc).isoformat(),status='Draft',**fields))
                studio.store(db,name,rows)
            return dict(snapshots=[row for row in rows if not route or row['route']==route])
        if action in architecture.OPS:return architecture.run(db,project,g,action,a,desktop)
        if action in ('memory','remember','baseline'):
            import experience
            return experience.run(db,project,a,desktop,action)
        if action in craft.OPS:return craft.run(db,project,action,a,desktop)
        if action=="tools":
            if a.get("confirmed") is not True:raise ValueError("Confirm the project tools")
            if a.get("client") not in (*CLIENTS,"Studio default") or a.get("engine") not in ["Unreal","Loop","Unity","Godot","Other","None"]:raise ValueError("Check builder and engine")
            if a.get("engine")!="None" and (not 1024<=int(a["port"])<=65535 or not re.fullmatch('/[a-zA-Z0-9._/-]*',a["path"])):raise ValueError("Check the port and path")
            bindings[project]=dict(client=a["client"],engine=a["engine"],root=g["root"],port=a.get("port",""),path=a.get("path",""))
            studio.store(db,"bindings",bindings)
            return bindings[project]
        if action=='level':
            scope=a.get('scope')
            if a.get('style') not in (*LEVELS,'Inherit') or scope not in ('project','task','global'):raise ValueError('Choose level and scope')
            k=project
            if scope=='task':
                if not any(t['id']==a.get('task') for t in g['tasks']):raise ValueError('Select a task')
                k+='/'+str(a['task'])
            if scope=='global':
                p['style']=a['style'] if a['style'] in LEVELS else 'Guided'
                studio.store(db,'profile',p)
            else:
                if a['style']=='Inherit':levels.pop(k,None)
                else:levels[k]=a['style']
                studio.store(db,'levels',levels)
            return levels
        if action=='probe':
            try:return bridge(a['engine'],a['port'],a['path'],a.get('secret',''))
            except (http.client.HTTPException,OSError,UnicodeError,AttributeError,KeyError,TypeError):
                raise ValueError("No valid MCP response. Check that the editor is running and confirm the endpoint.") from None
        if action=='note':
            if a.get('area') not in ('Design','Work','Builds') or not all(isinstance(a.get(x),str) and a[x].strip() for x in ('title','text')):raise ValueError('Include a title and description.')
            path=a.get('path','')
            if path and (not Path(path).is_absolute() or not Path(path).is_file()):raise ValueError('Check the absolute reference path.')
            return dict(entry=studio.m.append(db,project,'evidence',dict(frontier=a['area'],title=a['title'],text=a['text'],path=path)))
        if action=='board':
            case=json.loads(db.execute('SELECT data FROM projects WHERE id=?',(project,)).fetchone()[0])
            entries=[]
            for i,kind,body,date in db.execute('SELECT id,kind,body,created FROM entries WHERE project=? ORDER BY id DESC',(project,)):
                try:r=json.loads(body)
                except ValueError:r=body
                if isinstance(r,dict) and r.get('frontier') in ('Design','Work','Builds'):
                    entries.append(dict(r,id=i,date=date))
                elif kind in ('decision','handoff') and len(entries)<60:
                    entries.append(dict(id=i,date=date,frontier='Design' if kind=='decision' else 'Work',title=kind.capitalize(),text=body[:2000]))
            return dict(binding=bindings.get(project) if bindings.get(project,{}).get("root")==g["root"] else None,game=g,case=case,entries=entries,connection=link,levels=levels,level=p['style'])

def agent(file,**args):
    import owner
    owner.DB=Path(file).resolve()
    if "desktop" in args:raise ValueError("Desktop only")
    return run(file,**args)


def register(client,file,confirm=None):
    """Only from an owner window with a reviewed, unchanged user config."""
    import hashlib,time
    exe=shutil.which({'Codex':'codex','Claude Code':'claude'}[client])
    if not exe:raise ValueError('Client not found')
    cfg=Path.home()/('.codex/config.toml' if client=='Codex' else '.claude.json')
    if cfg.is_symlink():raise ValueError('Use the client to manage a linked config.')
    original=cfg.read_bytes() if cfg.exists() else b''
    config=(tomllib.loads if client=='Codex' else json.loads)(original.decode('utf-8-sig')) if original else {}
    servers=config.get('mcp_servers' if client=='Codex' else 'mcpServers',{})
    if 'frontier' in servers:raise ValueError('Frontier already exists in this client. Inspect it in client settings.')
    python=Path(sys.executable).with_name('python.exe')
    args=[exe,'mcp','add']+([] if client=='Codex' else ['--scope','user','--transport','stdio'])+['frontier','--',str(python),str(BASE/'workbench.py'),'--db',str(file),'serve']
    cmd=subprocess.list2cmdline(args)
    digest=hashlib.sha256(original+cmd.encode()).hexdigest()
    if not confirm:return dict(preview=cmd,config=str(cfg),digest=digest)
    if digest!=confirm:raise ValueError('Client settings changed. Preview again.')
    if cfg.exists():
        backup=cfg.with_name(cfg.name+'.frontier-'+str(time.time_ns())+'.bak')
        with backup.open('xb') as f:f.write(original)
    try:
        result=subprocess.run(args,cwd=BASE,capture_output=True,timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired:raise ValueError('Registration timed out. Check your client settings.')
    if result.returncode or not client_info()[client]['registration'].startswith('Registered'):
        raise ValueError('Registration could not be verified. Check your client configuration and adjacent backup.')
    return dict(message='Registered. Reload MCP tools or start a fresh chat and ask for frontier_workspace status.')

