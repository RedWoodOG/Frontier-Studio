import json,glob,sqlite3
for f in glob.glob('frontier-*.jsonl'):
 d=[json.loads(l) for l in open(f,encoding='utf8') if l.endswith('\n')]
 print(f,len(d),[e['item']['text'][:200] for e in d if e.get('item',{}).get('type')=='agent_message'][-1:])
 print([e['item'].get('tool') for e in d if e.get('type')=='item.started' and e['item'].get('tool','')!='exec' and 'tool' in e['item']][-6:])
for f in glob.glob('puzzle*.events'):
 actions=[c for l in open(f,encoding='utf8') if l.endswith('\n') for d in [json.loads(l)] if d.get('type')=='assistant' for c in d['message']['content'] if c['type']=='tool_use']
 print(f,len(actions),[(v['name'],str(v['input'].get('command',v['input'].get('file_path','')))[:105]) for v in actions[-2:]])
print(sqlite3.connect('workbench.sqlite3').execute('select id,project,kind,length(body) from entries').fetchall())
