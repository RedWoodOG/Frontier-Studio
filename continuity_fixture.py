"""Synthetic fixtures only. Never point at an existing ledger."""
import sqlite3,json
from contextlib import closing
import continuity as core, studio

def request(root,client='claude',**kw):return dict(root=str(root),client=client,session='test',**kw)
def fixture(folder):
    file=folder/'trial.sqlite3'
    file.touch(exist_ok=False)
    roots={k:folder/k for k in ('amber','birch')}
    with closing(sqlite3.connect(file)) as db,db:
        db.executescript('create table projects(id text primary key,data text not null);create table entries(id integer primary key,project text,kind text,body text,ref integer,created text default current_timestamp);create table wb03(project text,name text,body text,primary key(project,name));')
        for k,root in roots.items():
            root.mkdir()
            db.execute('insert into projects values(?,?)',(k,json.dumps(dict(title=k,milestone='Review the route for the ferry landing'))))
            db.execute("insert into wb03 values(?,'inventory',?)",(k,json.dumps(dict(root=str(root),extra=[],adapter='web',files=[],roots=[]))))
        studio.store(db,'profile',dict(games={k:str(r) for k,r in roots.items()},when='test',style='Guided',name='Test',brand='Frontier',share=False,preferences=''))
        studio.store(db,'connection',dict(client='Claude Code',route='MCP',when='test'))
    for k,root in roots.items():
        for c in core.CLIENTS:core.run(file,'continuity_grant',k,dict(client=c,read=True,record=True,confirmed=True),True)
        text,reason,rejected=('Use an illustrated relief map. Copper wren MAUVE-731.','Live terrain exposed hidden tunnel entrances.','live terrain rendering') if k=='amber' else ('Use live terrain rendering. Glass newt TEAL-482.','The illustration concealed seasonal changes in the pass.','illustrated relief map')
        core.run(file,'continuity_decide',k,dict(subject='map',text=text,reason=reason,rejected=rejected,event='map-intent',previous=0),True)
    return file,roots
