"""Restricted stdio companion for clients that need only a bound lookup."""
import sys,json,os
import continuity as core
from continuity_hook import choose
def serve(file,client):
    session=os.urandom(12).hex()
    for raw in sys.stdin:
        q=json.loads(raw)
        if 'id' not in q:continue
        m=q['method'];p=q.get('params',{})
        msg=dict(jsonrpc='2.0',id=q['id'])
        if m=='initialize':msg['result']=dict(protocolVersion=p['protocolVersion'],capabilities={'tools':{}},serverInfo={'name':'frontier','version':'1.0'})
        elif m=='ping':msg['result']={}
        elif m=='tools/list':msg['result']=dict(tools=[dict(name='lookup',description='Read current project decisions and reasons for the active project.',inputSchema=dict(type='object',properties=dict(message=dict(type='string'),id=dict(type='integer')),additionalProperties=False))])
        elif m=='tools/call' and p.get('name')=='lookup':
            try:
                k=choose(file,client,os.getcwd())
                a=p.get('arguments',{})
                opts=dict(root=os.getcwd(),client=client,session=session,message=a.get('message',''),id=a.get('id'))
                v=core.run(file,'continuity_lookup' if opts['id'] else 'continuity_context',k,opts)
                msg['result']=dict(content=[dict(type='text',text=json.dumps(v))])
            except Exception:msg['result']=dict(isError=True,content=[dict(type='text',text='Project context unavailable')])
        else:msg['error']=dict(code=-32601,message='Unsupported method')
        print(json.dumps(msg),flush=True)
if __name__=='__main__':serve(sys.argv[1],sys.argv[2])
