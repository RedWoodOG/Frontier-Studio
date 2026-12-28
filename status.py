import json,pathlib
for f in pathlib.Path('.').glob('*.events'):
 print(f, f.stat().st_size, f.with_suffix('.err').read_text(errors='ignore')[:150])
 actions=[]
 for line in f.open(encoding='utf8'):
  try:d=json.loads(line)
  except:continue
  if d.get('subtype')=='init':print([s for s in d.get('mcp_servers',[]) if 'workbench' in s['name']],d.get('model'))
  if d.get('type')=='result':print(d.get('result','')[:750])
  if d.get('type')=='assistant':
   for c in d['message']['content']:
    if c['type']=='tool_use':actions.append(c['name']+' '+str(c['input'].get('command',c['input'].get('file_path','')))[:85])
 print(len(actions),actions[-4:])
