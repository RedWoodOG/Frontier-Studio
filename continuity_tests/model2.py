import os,sys,pathlib,subprocess as sp,time,json,shutil,urllib.request,hashlib,threading,datetime as dt,socket,random,secrets,re
from http.server import HTTPServer,BaseHTTPRequestHandler
P=pathlib.Path
here=P(__file__).resolve().parent
home=here/'scratch'
home.mkdir(exist_ok=True)
def write(p,s):
 p.parent.mkdir(exist_ok=True,parents=True);p.write_text(s,encoding='utf8')
def env(path):
 e={k:v for k,v in os.environ.items() if k.upper() in ('PATH','SYSTEMROOT','COMSPEC','PATHEXT','TEMP','PROGRAMFILES','PROGRAMFILES(X86)','WINDIR','OS','NUMBER_OF_PROCESSORS','PROCESSOR_ARCHITECTURE','SYSTEMDRIVE','PUBLIC','PROGRAMDATA')}
 for name in ('USERPROFILE','HOME','APPDATA','LOCALAPPDATA','TMP','TEMP','CLAUDE_CONFIG_DIR','XDG_CONFIG_HOME','XDG_CACHE_HOME'):
  d=path/name;d.mkdir(parents=True,exist_ok=True);e[name]=str(d)
 e.update(ANTHROPIC_AUTH_TOKEN='ollama',ANTHROPIC_BASE_URL='http://127.0.0.1:17392',CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC='1',DISABLE_AUTOUPDATER='1',CLAUDE_CODE_DISABLE_AUTO_MEMORY='1',OLLAMA_HOST='127.0.0.1:17392',OLLAMA_MODELS=str(home/'models'),OLLAMA_NO_CLOUD='1',OLLAMA_CONTEXT_LENGTH='16384',OLLAMA_KEEP_ALIVE='3m',CLAUDE_CODE_DISABLE_BACKGROUND_TASKS='1',ENABLE_TOOL_SEARCH='false',NO_COLOR='1')
 return e
def prepare():
 fromroot=P(os.environ['OLLAMA_MODELS']);dst=home/'models'
 rel=P('manifests/registry.ollama.ai/library/qwen2.5/3b')
 meta=json.loads((fromroot/rel).read_bytes())
 for ob in meta['layers']+[meta['config']]:
  r=P('blobs')/ob['digest'].replace(':','-')
  (dst/r).parent.mkdir(exist_ok=True,parents=True)
  if not (dst/r).exists():shutil.copyfile(fromroot/r,dst/r)
  with (dst/r).open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==ob['digest'][7:]
 (dst/rel).parent.mkdir(exist_ok=True,parents=True);shutil.copyfile(fromroot/rel,dst/rel)
 print('local model',meta['layers'][0]['digest'],flush=True)
def serve():
 prepare()
 with socket.socket() as s:s.bind(('127.0.0.1',17392))
 proc=sp.Popen([shutil.which('ollama'),'serve'],cwd=home,env=env(home/'srv2'),stdout=open(home/'srv2.log','w'),stderr=sp.STDOUT,creationflags=sp.CREATE_NO_WINDOW)
 for _ in range(70):
  time.sleep(.3)
  if proc.poll()!=None:raise RuntimeError('server exit')
  try:
   with urllib.request.urlopen('http://127.0.0.1:17392/api/version',timeout=1) as r:print(r.read(),flush=True);return proc
  except OSError: pass
 proc.terminate();raise RuntimeError('startup')
def command(prompt):
 return [shutil.which('claude'),'-p',prompt,'--model','qwen2.5:3b','--setting-sources','user','--no-session-persistence','--strict-mcp-config','--tools','Read','--allowedTools','Read(./notes.md),mcp__frontier__lookup','--permission-mode','dontAsk','--system-prompt','You are a game development assistant. Use available project context for project questions. When history is relevant and not provided, read notes.md in the current project. Report only grounded information. Discuss requests unless edits are explicitly requested.','--output-format','stream-json','--verbose']
