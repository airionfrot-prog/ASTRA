"""Actual Vite UI and SQLite owner bridge; explicit synthetic public metadata fixture, no live requests."""
import functools,json,os,subprocess,sys,tempfile,threading,time
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
here=Path(__file__).resolve().parents[1];core=Path(os.environ.get('ASTRID_QA_CORE',here.parents[1]));sys.path.insert(0,str(core))
from core.adapters.storage import profile
from core.application.runtime_monitor import evaluate,state
out=Path(os.environ.get('ASTRID_QA_OUT','/tmp/ast-stage8/monitor'));out.mkdir(parents=True,exist_ok=True)
csp=json.loads((here/'src-tauri/tauri.conf.json').read_text())['app']['security']['csp']
class H(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def end_headers(self):self.send_header('Content-Security-Policy',csp);return super().end_headers()
with tempfile.TemporaryDirectory() as tmp:
 folder=Path(tmp)/'owner';folder.mkdir()
 # Actual core IPC process, no worker or internet. Synthetic fixture responses
 # are inserted exclusively via the monitor's real parser/transaction pipeline.
 env=dict(os.environ);proc=subprocess.Popen([os.getenv('ASTRID_QA_PYTHON',sys.executable),'-c','from pathlib import Path;import sys;from core.api.desktop import serve;serve(Path(sys.argv[1]))',str(folder)],cwd=core,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf8',env=env)
 lock=threading.Lock()
 def call(data):
  with lock:
   proc.stdin.write(json.dumps(data,ensure_ascii=False)+'\n');proc.stdin.flush();s=proc.stdout.readline()
   if not s:raise RuntimeError('core died '+proc.stderr.read())
   return json.loads(s)
 def status():return call({'op':'runtime','action':'model.monitor.status'})
 server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=str(here/'dist')));threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   br=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/tmp/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=br.new_context(viewport={'width':1440,'height':1000},locale='ru-RU');p=ctx.new_page();p.set_default_timeout(15000);errors=[];external=[];p.on('pageerror',lambda e:errors.append(str(e)));base='http://127.0.0.1:'+str(server.server_port)
   def route(r):
    if r.request.url.startswith(base+'/') or r.request.url.startswith(('data:','blob:')):r.continue_()
    else:external.append(r.request.url);r.abort()
   p.route('**/*',route);p.expose_binding('__astridInvoke',lambda source,cmd,args:call(args['request']));p.add_init_script("window.__TAURI_INTERNALS__={invoke:(c,a)=>window.__astridInvoke(c,a)}")
   p.goto(base,wait_until='networkidle');p.get_by_role('button',name='Полевой журнал',exact=True).click();f=p.locator('astrid-field')
   def get(n):return f.get_by_role('button',name=n,exact=True)
   def approve(n):p.once('dialog',lambda a:a.accept());get(n).click()
   get('Система').click();f.get_by_text('Обновления моделей и локальных движков',exact=True).click();assert not status()['config']['enabled'];f.get_by_text('Нет подтверждённых наблюдений из выбранных каталогов.',exact=True).wait_for()
   p.get_by_label('Фоновый монитор официальных релизов',exact=True).check();p.get_by_label('Источник Qwen · модели',exact=True).check();approve('Сохранить выбор источников релизов')
   get('Запланировать ближайшую проверку моделей').wait_for();assert status()['config']['sources']==['qwen'] and not status()['cards']
   approve('Запланировать ближайшую проверку моделей');assert not status()['cards']
   # The metadata fixture names intentionally make it clear that this is not live information.
   def item(name,sha):return {'id':'Qwen/'+name,'sha':sha*40,'pipeline_tag':'text-generation','private':False,'createdAt':'2027-01-02T00:00:00Z','lastModified':'2027-01-02T00:00:00Z'}
   with profile(folder) as db:
    at=max(int(time.time()),state(db,'qwen')['next']);res=evaluate(db,at,lambda k,e:{'status':200,'etag':'"fixture1"','data':[item('ASTRID-QA-baseline','a')]});assert res['newCandidates']==0
    at=state(db,'qwen')['next'];res=evaluate(db,at,lambda k,e:{'status':200,'etag':'"fixture2"','data':[item('ASTRID-QA-new-fixture','b'),item('ASTRID-QA-baseline','a')]});assert res['newCandidates']==1
   get('Обновить состояние монитора моделей').click();f.get_by_text('Qwen/ASTRID-QA-new-fixture',exact=True).wait_for();f.get_by_text('VRAM/ОЗУ и качество: не проверены',exact=True).first.wait_for();candidate=next(x for x in status()['cards'] if not x['read']);assert candidate['hardwareSuitability']=='unknown';assert candidate['officialPage']=='https://huggingface.co/Qwen/ASTRID-QA-new-fixture'
   f.get_by_text('Qwen/ASTRID-QA-new-fixture',exact=True).scroll_into_view_if_needed();p.screenshot(path=str(out/'01-release-metadata-fixture.png'));get('Прочитано '+candidate['id'][:8]).click();f.get_by_text('Новых кандидатов: 0',exact=True).wait_for();assert status()['unread']==0
   p.get_by_label('Фоновый монитор официальных релизов',exact=True).uncheck();approve('Сохранить выбор источников релизов');get('Запланировать ближайшую проверку моделей').wait_for(state='detached');p.get_by_label('Фоновый монитор официальных релизов',exact=True).wait_for();assert not status()['config']['enabled']
   assert not errors and not external,(errors,external);print('PASS Stage8 actual UI/SQLite consent, scheduling, synthetic metadata baseline+new candidate, review, unknown hardware, no network/auto-install, disable.',flush=True);br.close()
 finally:
  proc.stdin.close();proc.wait(timeout=15);server.shutdown()
