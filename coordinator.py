"""Headless, per-user Frontier coordinator and client receipt store. Windows 11."""
import os,sys,json,time,threading,socket,socketserver,secrets,hmac,sqlite3,subprocess,msvcrt
from pathlib import Path
from contextlib import closing
import continuity as core

VERSION=1
_launch_lock=threading.Lock()
def home(file):
    tag=core.digest([str(Path(__file__).resolve()).lower(),str(Path(file).resolve()).lower()])[:18]
    p=Path(os.environ['LOCALAPPDATA'])/'FrontierStudio'/'Continuity'/tag
    p.mkdir(parents=True,exist_ok=True)
    return p

def audit(file):
    db=sqlite3.connect(home(file)/'receipts.db',timeout=.3)
    db.execute('create table if not exists events(id text primary key,at real,game text,client text,session text,subject text,revision integer,route text,outcome text,ms integer)')
    db.execute('create table if not exists selections(id text primary key,ids text)')
    return db
def current(file,k,rev):
    # A previously observed higher revision is evidence of a replaced/restored ledger.
    with closing(audit(file)) as db:
        top=db.execute("select max(revision) from events where game=? and outcome='returned'",(k,)).fetchone()[0]
    if top and top>rev:raise ValueError('Ledger revision regressed')
def recent(file,k,c,s=None):
    with closing(audit(file)) as db:
        db.row_factory=sqlite3.Row
        q='select * from events left join selections using(id) where game=? and client=? and at>=?'
        args=[k,c,time.time()-7*86400]
        if s is not None:q+=' and session=?';args.append(core.digest(s))
        return [dict(x) for x in db.execute(q+' order by at desc limit 8',args)]
def log(file,k,c,s,subject,rev,route,outcome,ms,selected=None):
    with closing(audit(file)) as db,db:
        db.execute('delete from events where at<?',(time.time()-7*86400,))
        db.execute('delete from selections where id not in (select id from events)')
        key=secrets.token_hex(8)
        if selected:db.execute('insert into selections values(?,?)',(key,json.dumps(selected)))
        db.execute('insert into events values(?,?,?,?,?,?,?,?,?,?)',(key,time.time(),k,c,core.digest(s),subject,rev,route,outcome,ms))

def sign(key,b):return hmac.digest(key,b,'sha256').hex().encode()
def read(stream):
    b=stream.readline(1048576)
    if not b.endswith(b'\n'):raise ValueError('Invalid protocol')
    return b[:-1]
def rpc(file,request):
    info=json.loads((home(file)/'endpoint.json').read_text())
    key=bytes.fromhex(info['key'])
    with socket.create_connection(('127.0.0.1',info['port']),timeout=.7) as sock,sock.makefile('rb') as f:
        nonce=secrets.token_hex(24).encode()
        sock.sendall(nonce+b'\n')
        challenge,proof=read(f).split(b' ')
        if not hmac.compare_digest(proof,sign(key,b'host'+nonce+challenge)):raise ValueError('Wrong service')
        body=json.dumps(dict(request,version=VERSION)).encode()
        sock.sendall(sign(key,b'call'+challenge+body)+b' '+body+b'\n')
        proof,result=read(f).split(b' ',1)
        if not hmac.compare_digest(proof,sign(key,b'reply'+nonce+result)):raise ValueError('Invalid reply')
        obj=json.loads(result)
        if obj['version']!=VERSION or obj.get('error'):raise ValueError('Service unavailable')
        return obj['value']

class Handler(socketserver.StreamRequestHandler):
    timeout=1
    def handle(self):
        srv=self.server;key=srv.secret
        nonce=read(self.rfile);challenge=secrets.token_hex(24).encode()
        self.wfile.write(challenge+b' '+sign(key,b'host'+nonce+challenge)+b'\n')
        sig,body=read(self.rfile).split(b' ',1)
        if not hmac.compare_digest(sig,sign(key,b'call'+challenge+body)):return
        q=json.loads(body)
        if q.get('version')!=VERSION:return
        try:
            op=q['op']
            if op in ('status','stop'):
                v=dict(running=True,pid=os.getpid(),version=VERSION,index=srv.status)
            elif op in ('context','brief','record','lookup','bind'):
                v=core.run(srv.file,'continuity_'+op,q['project'],q['options'])
            else:return
            result=dict(version=VERSION,value=v)
        except Exception:result=dict(version=VERSION,error=True)
        raw=json.dumps(result).encode()
        self.wfile.write(sign(key,b'reply'+nonce+raw)+b' '+raw+b'\n')
        if q['op']=='stop':srv.shutdown()

class Server(socketserver.ThreadingTCPServer):
    request_queue_size=40
    daemon_threads=True
    def handle_error(self,*args):pass

def watch(srv):
    # Incrementally track registered editable dependencies, never walk a game.
    seen={};stamp={};generation=0
    while not srv.done.is_set():
        try:
            current={}
            with closing(core.connect(srv.file)) as db:
                db.execute('begin')
                for k,clients in core.grants(db).items():
                    if not any(g['read'] for g in clients.values()):continue
                    try:root,_=core.registration(db,k)
                    except (ValueError,OSError):continue
                    if not any(g['read'] and g['identity']==[core.identity(srv.file),core.identity(root)] for g in clients.values()):continue
                    rev=core.revision(db,k)
                    if seen.get(k,(None,))[0]!=rev:
                        seen[k]=(rev,{m['source'] for m in core.metadata(db,k).values() if m.get('source')})
                    current[k]=rev
                    for rel in seen[k][1]:
                        try:
                            p=core.source(root,rel).stat();current[k,rel]=(p.st_mtime_ns,p.st_size)
                        except (ValueError,OSError):current[k,rel]=None
            if current!=stamp:generation+=1
            stamp=current
            srv.status=dict(generation=generation,checked=time.time(),sources=len([x for x in current if isinstance(x,tuple)]))
        except Exception:srv.status={'unavailable':True}
        srv.done.wait(2)

def serve(file):
    folder=home(file)
    with (folder/'instance.lock').open('a+b') as lock:
        lock.seek(0)
        try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:return
        with Server(('127.0.0.1',0),Handler) as srv:
            srv.file=file;srv.secret=secrets.token_bytes(32);srv.status={};srv.done=threading.Event()
            tmp=folder/'endpoint.new'
            tmp.write_text(json.dumps(dict(key=srv.secret.hex(),port=srv.server_address[1])))
            tmp.replace(folder/'endpoint.json')
            threading.Thread(target=watch,args=(srv,),daemon=True).start()
            try:srv.serve_forever(.08)
            finally:
                srv.done.set()
                (folder/'endpoint.json').unlink(missing_ok=True)

def ping(file):
    try:return rpc(file,{'op':'status'})
    except Exception:return dict(running=False)
def manage(file,op):
    if op=='status':return ping(file)
    path=home(file)/'endpoint.json'
    if op in ('stop','restart','repair'):
        if ping(file)['running']:
            rpc(file,dict(op='stop'))
            for _ in range(25):
                if not path.exists():break
                time.sleep(.08)
        if op=='stop':return ping(file)
    with closing(core.connect(file)) as db:db.execute('select id from projects limit 1')
    if not ping(file)['running']:
        with _launch_lock:
            if ping(file)['running']:return ping(file)
            child=subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'serve','--db',str(Path(file).resolve())],creationflags=subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            threading.Thread(target=child.wait,daemon=True).start()
            for _ in range(36):
                p=ping(file)
                if p['running']:return p
                time.sleep(.09)
    else:return ping(file)
    raise ValueError('Coordinator failed to start. Direct reads still available.')
def health(file,k):
    return dict(service=ping(file),clients={c:recent(file,k,c) for c in core.CLIENTS},input_observed='unknown',applied='unknown')

def probe():
    import tempfile
    from continuity_fixture import fixture,request
    with tempfile.TemporaryDirectory() as tmp:
        file,roots=fixture(Path(tmp))
        results=[]
        for k,root in roots.items():
            a=request(root,message='What were we thinking about the map?')
            x=core.run(file,'continuity_context',k,a)
            results.append(x['records'][0]['text'])
        return dict(passed='copper' in results[0].lower() and 'glass' in results[1].lower(),stage='Synthetic selection only. No model called.',answers=results)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('op',choices=['serve','start','status','stop','restart','repair','inspect','purge','probe'])
    p.add_argument('--db',default=str(Path(__file__).with_name('workbench.sqlite3')))
    a=p.parse_args()
    if a.op=='serve':serve(a.db)
    elif a.op=='probe':print(json.dumps(probe()))
    elif a.op in ('inspect','purge'):
        with closing(audit(a.db)) as db,db:
            if a.op=='purge':db.execute('delete from events');db.execute('delete from selections')
            print(json.dumps(db.execute('select * from events left join selections using(id) where at>=? order by at desc',(time.time()-7*86400,)).fetchall()))
    else:print(json.dumps(manage(a.db,a.op)))
