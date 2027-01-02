"""Production Desktop route + actual JSONL core. Input media is Chromium synthetic, not a physical mic."""
import json, tempfile, subprocess, threading, functools, os, sys, base64, io, wave
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
here=Path(__file__).resolve().parents[1]
core=Path(os.environ.get('ASTRID_QA_CORE',here.parents[1]))
out=Path(os.environ.get('ASTRID_QA_OUT','/tmp/astrid-product/qa'));out.mkdir(parents=True,exist_ok=True)
class H(SimpleHTTPRequestHandler):
 def log_message(self,*a): pass
with tempfile.TemporaryDirectory() as tmp:
 proc=subprocess.Popen([os.getenv('ASTRID_QA_PYTHON',sys.executable),'-c','from pathlib import Path;import sys;from core.api.desktop import serve;serve(Path(sys.argv[1]))',tmp],cwd=core,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf8')
 lock=threading.Lock()
 def call(cmd,args):
  assert cmd=='calendar'
  with lock:
   proc.stdin.write(json.dumps(args['request'])+'\n');proc.stdin.flush()
   a=proc.stdout.readline()
   if not a:raise RuntimeError('core died '+proc.stderr.read())
   val=json.loads(a)
   if isinstance(val,dict) and val.get("error"):print("RPC failure",args["request"].get("op"),args["request"].get("action"),val,flush=True)
   return val
 server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=str(here/'dist')));threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   br=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
   ctx=br.new_context(viewport={'width':1440,'height':900},locale='ru-RU',permissions=['microphone'],accept_downloads=True)
   p=ctx.new_page();p.set_default_timeout(10000);errors=[];p.on('pageerror',lambda e: errors.append(str(e)))
   p.expose_binding('__astridInvoke',lambda source,cmd,args:call(cmd,args))
   p.add_init_script("window.__TAURI_INTERNALS__={invoke:(c,a)=>window.__astridInvoke(c,a)}")
   p.goto('http://127.0.0.1:'+str(server.server_port),wait_until='networkidle')
   def get(n):return p.get_by_role('button',name=n,exact=True)
   def shot(n):p.screenshot(path=str(out/(n+'.png')))
   get('Полевой журнал').click();p.get_by_role('heading',name='Полевая запись').wait_for()
   import iteration2_checks
   iteration2_checks.exercise(p,p.locator('astrid-field'),get,shot)
   if errors:raise AssertionError(errors)
   br.close()
 finally:
  proc.stdin.close();proc.wait(timeout=15);server.shutdown()
