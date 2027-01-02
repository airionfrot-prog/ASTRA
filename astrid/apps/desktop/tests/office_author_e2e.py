"""Owner-only Office creation using real Desktop production UI + SQLite + native OOXML. No external accounts."""
import base64,functools,io,json,os,subprocess,sys,tempfile,threading,zipfile
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
here=Path(__file__).resolve().parents[1]
core=Path(os.environ.get('ASTRID_QA_CORE',here.parents[1]))
out=Path(os.environ.get('ASTRID_QA_OUT','/tmp/ast-stage4/office'));out.mkdir(parents=True,exist_ok=True)
csp=json.loads((here/'src-tauri/tauri.conf.json').read_text())['app']['security']['csp']
class H(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def end_headers(self):
  self.send_header('Content-Security-Policy',csp);return super().end_headers()
with tempfile.TemporaryDirectory() as tmp:
 tmp=Path(tmp);profile=tmp/'profile';profile.mkdir();project=tmp/'project';project.mkdir();(project/'qa.py').write_text('raise RuntimeError("not executed")\n');(project/'broken.py').write_text('def broken(\n')
 env={**os.environ,'ASTRID_PROJECT_ROOT':str(project)}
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
   # Import explicit synthetic authoring blueprints, verify actual downloaded file content.
   sys.path.insert(0,str(core))
   from tests.test_office_author import DOC,PPT,XLS,check
   get('Мастерская').click();get('Создать редактируемый Office').click()
   for spec in (DOC,PPT,XLS):
    inside('Расширенный JSON: точное оформление');fill('JSON структура Office',json.dumps(spec,ensure_ascii=False));get('Применить JSON структуры').click()
    field.get_by_text(spec['title'],exact=False).count() # text is in input
    assert p.get_by_label('Название файла Office',exact=True).input_value()==spec['title']
    if spec['format']=='docx':
     assert p.get_by_label('Фрагмент Раздел 1 1 1',exact=True).input_value()=='Определение: '
     assert p.get_by_label('Полужирный Раздел 1 1 1',exact=True).is_checked()
    approve('Создать и сохранить настоящий Office')
    try:field.get_by_text('Проверен пакет',exact=False).wait_for()
    except Exception:
     print('UI status:',p.locator('astrid-field').locator('#field-status').inner_text(),flush=True);raise
    with p.expect_download() as dl:get('Скачать готовый '+spec['format'].upper()).click()
    data=Path(dl.value.path()).read_bytes();check(spec['format'],data);(out/('fixture.'+spec['format'])).write_bytes(data)
    field.get_by_text('Проверен пакет',exact=False).scroll_into_view_if_needed();shot('office-'+spec['format'])
   get('Открыть точную правку').click()
   field.get_by_text('В пакете:',exact=False).wait_for()
   assert not attempts,attempts
   if errors:raise AssertionError(errors)
   print('PASS author production UI: native DOCX/PPTX/XLSX chart/table/formula/notes, exact bytes, optional typed rich text, exact revision editor, no external requests',flush=True)
   br.close()
 finally:
  proc.stdin.close();proc.wait(timeout=15);server.shutdown()
