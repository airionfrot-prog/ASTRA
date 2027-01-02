"""Production ASTRID paused plan review through actual JSONL core and SQLite."""
import functools,json,os,subprocess,sys,tempfile,threading,uuid
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
here=Path(__file__).resolve().parents[1];core=Path(os.environ.get('ASTRID_QA_CORE',here.parents[1]));out=Path(os.environ.get('ASTRID_QA_OUT','/tmp/ast-stage9-plan'));out.mkdir(parents=True,exist_ok=True)
csp=json.loads((here/'src-tauri/tauri.conf.json').read_text())['app']['security']['csp']
class H(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def end_headers(self):self.send_header('Content-Security-Policy',csp);return super().end_headers()
with tempfile.TemporaryDirectory() as tmp:
 folder=Path(tmp)/'profile';folder.mkdir();init="from pathlib import Path;import sys;from core.api.desktop import serve;serve(Path(sys.argv[1]))";proc=subprocess.Popen([os.getenv('ASTRID_QA_PYTHON',sys.executable),'-c',init,str(folder)],cwd=core,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf8',env=os.environ.copy());lock=threading.Lock()
 def call(q):
  with lock:
   proc.stdin.write(json.dumps(q)+'\n');proc.stdin.flush();r=proc.stdout.readline()
   if not r:raise RuntimeError('core died '+proc.stderr.read())
   return json.loads(r)
 def rt(a,**kw):
  r=call(dict(op='runtime',action=a,requestId=str(uuid.uuid4()),**kw));assert not r.get('error'),r;return r
 server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=str(here/'dist')));threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  # Establish durable paused plan before opening UI so background ticks cannot
  # accidentally complete it before the human can inspect its future steps.
  plan=rt('plan.enqueue',title='QA paused future steps',steps=[{'tool':'system.health','args':{}},{'tool':'memory.search','args':{'query':'original future fixture'}}])['plan'];pid=plan['id'];short=pid[:8];paused=rt('plan.control',id=pid,command='pause')['plan'];assert paused['state']=='paused';before=paused['revision']
  with sync_playwright() as pw:
   br=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/tmp/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=br.new_context(viewport={'width':1366,'height':920},locale='ru-RU');p=ctx.new_page();p.set_default_timeout(20000);errors=[];external=[];p.on('pageerror',lambda e:errors.append(str(e)));base='http://127.0.0.1:'+str(server.server_port)
   def route(r):
    if r.request.url.startswith(base+'/') or r.request.url.startswith(('data:','blob:')):r.continue_()
    else:external.append(r.request.url);r.abort()
   p.route('**/*',route);p.expose_binding('__astridInvoke',lambda source,cmd,args:call(args['request']) if source['frame']==p.main_frame else {'error':'not_parent'});p.add_init_script("if(window===window.top)window.__TAURI_INTERNALS__={invoke:(c,a)=>window.__astridInvoke(c,a)}")
   p.goto(base,wait_until='networkidle');p.get_by_role('button',name='Полевой журнал',exact=True).click();f=p.locator('astrid-field');f.get_by_role('button',name='Поручения',exact=True).click()
   f.get_by_role('button',name='Проверить и изменить будущие шаги '+short,exact=True).click();field=f.get_by_label('Новые будущие шаги '+short,exact=True);assert 'original future fixture' in field.input_value()
   field.fill(json.dumps([{'tool':'memory.search','args':{'query':'reviewed future fixture'}}]));p.once('dialog',lambda a:a.accept());f.get_by_role('button',name='Сохранить проверенный остаток '+short,exact=True).click();f.get_by_role('button',name='Возобновить план',exact=True).wait_for();latest=rt('plan.get',id=pid)['plan'];assert latest['state']=='paused' and latest['revision']>before,latest;assert len(latest['steps'])==1 and latest['steps'][0]['tool']=='memory.search',latest
   p.screenshot(path=str(out/'stage9-reviewed-plan.png'));f.get_by_role('button',name='Возобновить план',exact=True).click()
   for _ in range(60):
    latest=rt('plan.get',id=pid)['plan']
    if latest['state']=='completed':break
    p.wait_for_timeout(250)
   assert latest['state']=='completed',latest;assert not errors and not external,(errors,external);print('PASS paused plan future-step review, exact revision, actual resume/completion, no JS/external',flush=True);br.close()
 finally:proc.stdin.close();proc.wait(timeout=20);server.shutdown()
