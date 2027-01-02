"""Owner-visible no-engine boundary, no simulated successful build."""
import base64,functools,io,json,os,subprocess,sys,tempfile,threading,zipfile
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
here=Path(__file__).resolve().parents[1]
core=Path(os.environ.get('ASTRID_QA_CORE',here.parents[1]))
out=Path(os.environ.get('ASTRID_QA_OUT','/tmp/ast-stage4/build-unavailable'));out.mkdir(parents=True,exist_ok=True)
csp=json.loads((here/'src-tauri/tauri.conf.json').read_text())['app']['security']['csp']
class H(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def end_headers(self):
  self.send_header('Content-Security-Policy',csp);return super().end_headers()
with tempfile.TemporaryDirectory() as tmp:
 tmp=Path(tmp);profile=tmp/'profile';profile.mkdir();project=tmp/'project';project.mkdir();(project/'qa.py').write_text('raise RuntimeError("not executed")\n');(project/'broken.py').write_text('def broken(\n')
 env={**os.environ,'ASTRID_PROJECT_ROOT':str(project),'ASTRID_PROJECT_BUILD_ENGINE':'','ASTRID_PROJECT_BUILD_IMAGE':''}
 init="from pathlib import Path;import sys;from core.api.desktop import serve;serve(Path(sys.argv[1]))"
 proc=subprocess.Popen([os.getenv('ASTRID_QA_PYTHON',sys.executable),'-c',init,str(profile)],cwd=core,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf8',env=env)
 lock=threading.Lock()
 def call(cmd,args):
  assert cmd=='calendar'
  with lock:
   proc.stdin.write(json.dumps(args['request'])+'\n');proc.stdin.flush()
   a=proc.stdout.readline()
   if not a:raise RuntimeError('core died '+proc.stderr.read())
   val=json.loads(a)
   if isinstance(val,dict) and val.get('error'):print('RPC failure',args['request'].get('op'),args['request'].get('action'),val,flush=True)
   return val
 server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=str(here/'dist')));threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   br=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/tmp/chromium'),args=['--no-sandbox','--disable-dev-shm-usage','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
   ctx=br.new_context(viewport={'width':1440,'height':900},locale='ru-RU',permissions=['microphone'],accept_downloads=True)
   p=ctx.new_page();p.set_default_timeout(15000);errors=[];attempts=[];p.on('pageerror',lambda e: errors.append(str(e)))
   base='http://127.0.0.1:'+str(server.server_port)
   def route(r):
    if r.request.url.startswith(base+'/') or r.request.url.startswith(('data:','blob:')):r.continue_()
    else:attempts.append(r.request.url);r.abort()
   p.route('**/*',route);p.expose_binding('__astridInvoke',lambda source,cmd,args:call(cmd,args))
   p.add_init_script("window.__TAURI_INTERNALS__={invoke:(c,a)=>window.__astridInvoke(c,a)}")
   p.goto(base,wait_until='networkidle');p.get_by_role('button',name='Полевой журнал',exact=True).click();field=p.locator('astrid-field')
   def get(n):return field.get_by_role('button',name=n,exact=True)
   def inside(n):field.get_by_text(n,exact=True).click()
   def fill(n,v):p.get_by_label(n,exact=True).fill(str(v))
   def approve(n):p.once('dialog',lambda d:d.accept());get(n).click()
   def rpc(action,args=None):return p.evaluate("([action,args])=>document.querySelector('astrid-field').rpc(action,args||{})",[action,args])
   def save(kind,title,meta=None):return rpc('entity.save',{'entity':{'kind':kind,'title':title,'meta':meta or {}},'requestId':p.evaluate('crypto.randomUUID()')})['entity']
   def shot(n):p.screenshot(path=str(out/(n+'.png')))
   get('Мастерская').click();get('Код и версии').click();inside('Изолированная сборка и тестирование')
   field.get_by_text('Изолированный образ/движок не готов',exact=False).wait_for();assert get('Предпросмотр изолированной сборки / теста').is_disabled()
   shot('build-sandbox-unavailable');assert not attempts,attempts
   if errors:raise AssertionError(errors)
   print('PASS actual developer UI rejects execution without approved local container runtime.',flush=True)
   br.close()
 finally:
  proc.stdin.close();proc.wait(timeout=15);server.shutdown()
