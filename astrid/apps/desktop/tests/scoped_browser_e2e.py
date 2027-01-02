"""Actual user entry point: isolated browser, selected quote and exact reviewed submission to synthetic fixture only."""
import base64,functools,io,json,os,subprocess,sys,tempfile,threading,zipfile
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler,BaseHTTPRequestHandler
from urllib.parse import parse_qsl
from playwright.sync_api import sync_playwright
here=Path(__file__).resolve().parents[1]
core=Path(os.environ.get('ASTRID_QA_CORE',here.parents[1]))
out=Path(os.environ.get('ASTRID_QA_OUT','/tmp/ast-stage4/browser'));out.mkdir(parents=True,exist_ok=True)
csp=json.loads((here/'src-tauri/tauri.conf.json').read_text())['app']['security']['csp']
class H(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def end_headers(self):
  self.send_header('Content-Security-Policy',csp);return super().end_headers()
hits=[]
class Site(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_GET(self):
  self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.end_headers();self.wfile.write('<title>QA local form</title><p>Учебная синтетическая страница.</p><form name="exercise" action="/submit" method="post"><label>Тема<input name="topic" required></label><button>Применить</button></form><form method="post"><input type="password" name="password" value="DO-NOT-READ"></form>'.encode())
 def do_POST(self):
  hits.append((self.path,parse_qsl(self.rfile.read(int(self.headers['Content-Length'])).decode())))
  self.send_response(200);self.end_headers();self.wfile.write(b'Fixture receipt')
site=ThreadingHTTPServer(('127.0.0.1',0),Site);threading.Thread(target=site.serve_forever,daemon=True).start();site_url='http://127.0.0.1:'+str(site.server_port)
with tempfile.TemporaryDirectory() as tmp:
 tmp=Path(tmp);profile=tmp/'profile';profile.mkdir();project=tmp/'project';project.mkdir();(project/'qa.py').write_text('raise RuntimeError("not executed")\n');(project/'broken.py').write_text('def broken(\n')
 env={**os.environ,'ASTRID_PROJECT_ROOT':str(project),'ASTRID_SCOPED_BROWSER_ENABLE':'1','ASTRID_SCOPED_BROWSER_TEST_ORIGIN':site_url,'ASTRID_SCOPED_CHROMIUM':os.environ.get('CHROMIUM_EXECUTABLE','/tmp/chromium')}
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
   get('Мастерская').click();get('Файлы и веб').click();inside('Изолированный браузер · просмотр и формы')
   fill('Адрес отдельного браузера',site_url);approve('Открыть новый изолированный сеанс');approve('Прочитать текущую страницу')
   field.get_by_text('QA local form',exact=True).wait_for();assert not hits
   assert 'DO-NOT-READ' not in p.locator('astrid-field').locator('textarea[aria-label="Текст изолированной страницы"]').input_value()
   p.get_by_label('Текст изолированной страницы').evaluate('(e)=>e.select()')
   approve('Сохранить выделенную цитату браузера');field.get_by_text('Источник сохранён',exact=False).wait_for()
   fill('Поле формы topic','Точная проверка');get('Подготовить форму 1').click()
   field.get_by_text('Действие ещё НЕ выполнено',exact=True).wait_for();assert not hits
   shot('browser-review')
   approve('Подтвердить точную отправку формы 1');field.get_by_text('Получен HTTP 200',exact=False).wait_for();assert hits==[('/submit',[('topic','Точная проверка')])]
   shot('browser-receipt');get('Закрыть изолированный сеанс').click();assert len(hits)==1
   assert not attempts,attempts
   if errors:raise AssertionError(errors)
   print('PASS scoped browser production UI: fresh context, reviewed private quote, exact one-time fixture form receipt, no external traffic.',flush=True)
   br.close()
 finally:
  proc.stdin.close();proc.wait(timeout=15);server.shutdown();site.shutdown();site.server_close()
