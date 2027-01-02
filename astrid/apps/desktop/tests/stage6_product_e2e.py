"""Actual production web entrypoint, real core/native bridge, synthetic preview service; no external model/account/device."""
import base64,functools,hashlib,io,json,os,subprocess,sys,tempfile,threading,uuid,zipfile
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
here=Path(__file__).resolve().parents[1];core=Path(os.environ.get('ASTRID_QA_CORE',here.parents[1]));sys.path.insert(0,str(core))
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_suggestions import evaluate
from tests.test_plotter_preview import CFG,SCENE,CODE
out=Path(os.environ.get('ASTRID_QA_OUT','/tmp/ast-stage6/product'));out.mkdir(parents=True,exist_ok=True)
csp=json.loads((here/'src-tauri/tauri.conf.json').read_text())['app']['security']['csp']
class H(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def end_headers(self):self.send_header('Content-Security-Policy',csp);return super().end_headers()
calls=[]
class Preview(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_POST(self):
  calls.append((self.path,json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
  raw=json.dumps({'gcode':CODE,'blocked':False,'preview_id':'synthetic-ui-preview-only','stats':{'fixture':True}}).encode()
  self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
def rid():return str(uuid.uuid4())
with tempfile.TemporaryDirectory() as tmp:
 root=Path(tmp);owner=root/'owner';target=root/'restored'; owner.mkdir()
 with profile(owner) as db:
  def seed(action,**args):return handle(db,owner,dict(action=action,requestId=rid(),**args))
  s=seed('entity.save',entity={'kind':'Task','title':'QA учебная серия','meta':{'status':'template','seriesRule':{'rrule':'FREQ=DAILY;COUNT=4','dtstart':'2027-01-02T09:00:00','timezone':'Europe/Moscow'}}})['entity']
  rec=seed('recording.begin',title='QA лекция',audioRef='fixture')['recording'];seed('recording.segment',recordingId=rec['id'],timeMs=2000,endMs=4500,provider='fixture',text='Домашнее задание: подготовить доклад. Термин называется условным. Важно запомнить эту формулировку.')
  seed('recording.finish',recordingId=rec['id'],durationMs=4500)
  with db:evaluate(db)
 preview=ThreadingHTTPServer(('127.0.0.1',0),Preview);threading.Thread(target=preview.serve_forever,daemon=True).start()
 env=dict(os.environ,ASTRID_PLOTTER_PREVIEW_ENABLE='1',ASTRID_PLOTTER_PREVIEW_URL='http://127.0.0.1:'+str(preview.server_port))
 proc=subprocess.Popen([os.getenv('ASTRID_QA_PYTHON',sys.executable),'-c','from pathlib import Path;import sys;from core.api.desktop import serve;serve(Path(sys.argv[1]))',str(owner)],cwd=core,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf8',env=env)
 lock=threading.Lock()
 def call(data):
  with lock:
   proc.stdin.write(json.dumps(data,ensure_ascii=False)+'\n');proc.stdin.flush();line=proc.stdout.readline()
   if not line:raise RuntimeError('core died '+proc.stderr.read())
   r=json.loads(line)
   if r.get('error'):print('RPC error',data.get('op'),data.get('action'),r,flush=True)
   return r
 def rpc(action,**args):return call({'op':'runtime','action':action,**args})
 ex=rpc('profile.export.begin',includePrivate=True,confirm='export-profile-with-private',requestId=rid());raw=b''.join(base64.b64decode(rpc('profile.export.get',exportId=ex['exportId'],part=n)['data']) for n in range(ex['parts']));assert hashlib.sha256(raw).hexdigest()==ex['sha256'];rpc('profile.export.drop',exportId=ex['exportId'],confirmId=ex['exportId'],requestId=rid())
 server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=str(here/'dist')));threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   br=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/tmp/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=br.new_context(viewport={'width':1440,'height':900},locale='ru-RU',accept_downloads=True);p=ctx.new_page();p.set_default_timeout(15000);errors=[];external=[];p.on('pageerror',lambda e:errors.append(str(e)));base='http://127.0.0.1:'+str(server.server_port)
   def route(r):
    if r.request.url.startswith(base+'/') or r.request.url.startswith(('data:','blob:')):r.continue_()
    else:external.append(r.request.url);r.abort()
   p.route('**/*',route);p.expose_binding('__astridInvoke',lambda source,cmd,args:call(args['request']));p.add_init_script("window.__TAURI_INTERNALS__={invoke:(c,a)=>window.__astridInvoke(c,a)}")
   p.goto(base,wait_until='networkidle');p.get_by_role('button',name='Полевой журнал',exact=True).click();f=p.locator('astrid-field')
   def get(n):return f.get_by_role('button',name=n,exact=True)
   def open_detail(n):f.get_by_text(n,exact=True).click()
   def fill(n,v):p.get_by_label(n,exact=True).fill(str(v))
   def approve(n):p.once('dialog',lambda a:a.accept());get(n).click()
   def shot(n):p.screenshot(path=str(out/(n+'.png')))
   # Actual restore of the exact SQLite bytes into a fresh sibling directory, then quarantine unchanged.
   get('Система').click();open_detail('Восстановление общей базы в новый профиль');p.get_by_label('Выбранный SQLite снимок').set_input_files({'name':'QA-profile.sqlite','mimeType':'application/octet-stream','buffer':raw});fill('Новая абсолютная папка профиля',target);approve('Проверить выбранный SQLite');get('Восстановить в новую папку').wait_for();shot('01-restore-plan');approve('Восстановить в новую папку');get('Карантин неизменённого восстановления').wait_for();assert (target/'calendar.sqlite').exists();p.reload(wait_until='networkidle');p.get_by_role('button',name='Полевой журнал',exact=True).click();get('Система').click();open_detail('Восстановление общей базы в новый профиль');get('Проверить состояние предыдущего восстановления').click();get('Карантин неизменённого восстановления').wait_for();approve('Карантин неизменённого восстановления');f.get_by_text('"quarantined": true',exact=False).wait_for();assert not target.exists();approve('Очистить только временную копию восстановления');f.get_by_text('Временные файлы удалены.',exact=False).wait_for()
   # Genuine exported format fixture (stored ZIP); independent asset verification and no replay.
   sourceId=rid();oldId=rid();htmlId=rid();payload=b'original audio fixture';h=hashlib.sha256(payload).hexdigest()
   manifest={'schema':'astrid-field-v1','stores':{'items':[{'id':sourceId,'kind':'Artifact','title':'QA-source.py','format':'source','body':'print("QA source")','created':1,'coreId':oldId,'versions':[{'at':1,'text':'print("QA source")','reason':'Оригинал'}]},{'id':htmlId,'kind':'Artifact','title':'QA-html','format':'html','body':'<h2>QA saved HTML</h2>','created':2,'versions':[]}],'assets':[{'hash':h,'file':{'path':'binary/assets-0.bin','type':'audio/wav','size':len(payload),'sha256':h}}],'parts':[],'outbox':[{'requestId':rid(),'itemId':sourceId}]}}
   buf=io.BytesIO()
   with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_STORED) as z:z.writestr('manifest.json',json.dumps(manifest));z.writestr('binary/assets-0.bin',payload)
   open_detail('Восстановить локальный журнал ZIP');p.get_by_label('Архив локального журнала').set_input_files({'name':'QA-journal.zip','mimeType':'application/zip','buffer':buf.getvalue()});get('Восстановить закрытый локальный журнал').wait_for();approve('Восстановить закрытый локальный журнал');f.get_by_text('Локальный журнал восстановлен;',exact=False).wait_for();v=p.evaluate("async id=>{let f=document.querySelector('astrid-field'),a=await AstridField.get(f.db,id);return {a,queue:await new Promise(r=>{let q=f.db.transaction('outbox').objectStore('outbox').count();q.onsuccess=()=>r(q.result)})}}",sourceId);assert v['a']['private'] and 'coreId' not in v['a'] and v['queue']==0,v; p.get_by_label('Архив локального журнала').set_input_files({'name':'QA-journal-again.zip','mimeType':'application/zip','buffer':buf.getvalue()});get('Восстановить закрытый локальный журнал').wait_for();approve('Восстановить закрытый локальный журнал');f.get_by_text('Локальный журнал не пуст.',exact=False).wait_for()
   get('Мастерская').click();get('Код и версии').click();get('QA-source.py').click();get('Закрепить открытую вкладку').click();p.get_by_label('Второе окно документа').select_option(htmlId);approve('Открыть второе окно');f.get_by_label('Исходный HTML',exact=True).wait_for();assert f.get_by_label('Исходный HTML',exact=True).input_value()=='<h2>QA saved HTML</h2>'
   p.reload(wait_until='networkidle');p.get_by_role('button',name='Полевой журнал',exact=True).click();get('Мастерская').click();approve('Восстановить вкладки и второе окно');f.get_by_label('Исходный HTML',exact=True).wait_for();assert f.get_by_label('Исходный HTML',exact=True).input_value()=='<h2>QA saved HTML</h2>'
   # Configure real recurrence, then review exact extractive lecture candidates and notification.
   get('Органайзер').click();open_detail('Автоматическое локальное расписание');p.get_by_label('Автоматически QA учебная серия').check();fill('Конец исключений QA учебная серия','2027-01-06');get('Проверить исключения QA учебная серия').click();p.get_by_label('Исключение 2027-01-03T06:00:00+00:00').select_option('skip');approve('Сохранить автоматическое расписание QA учебная серия');assert rpc('study.series.list')['items'][0]['overrides'][0]['action']=='skip'
   get('Поручения').click();center=f.locator('summary').filter(has_text='Центр уведомлений');center.click();n=rpc('notifications.list',limit=100)['items'][0];get('Проверить кандидаты лекции '+n['id'][:8]).click();f.get_by_text('Домашнее задание: подготовить доклад.',exact=False).first.wait_for();shot('03-lecture-notification');approve('Сохранить проверенный кандидат в задачи');assert any(x['meta'].get('recordingId')==rec['id'] and 'due' not in x['meta'] for x in rpc('entity.list',kind='Task',limit=100)['items']);get('Прочитано '+n['id'][:8]).click();assert rpc('notifications.list',limit=100)['items'][0]['read']
   # Real navigation and local service transport; no service other than preview can be reached.
   p.locator('.frid-rail').get_by_role('button',name='Плоттер',exact=True).click();p.get_by_label('Выбрать PenLab scene JSON').set_input_files({'name':'scene-page-1.json','mimeType':'application/json','buffer':json.dumps(SCENE).encode()});fill('Ширина листа мм',210);fill('Высота листа мм',297);fill('Подтверждённая конфигурация плоттера JSON',json.dumps(CFG));get('Проверить геометрию сцены').click();approve('Запросить только проверенный G-code preview');get('Скачать проверенный предпросмотр G-code').wait_for();assert [q[0] for q in calls]==['/api/gcode/preview'];get('Приблизить линии на листе').click();f.get_by_label('Осевые полилинии листа').scroll_into_view_if_needed();shot('04-plotter-preview')
   with p.expect_download() as dl:get('Скачать проверенный предпросмотр G-code').click()
   assert Path(dl.value.path()).read_text()==CODE and not errors and not external,(errors,external)
   p.set_viewport_size({'width':390,'height':844});assert p.evaluate('document.documentElement.scrollWidth')<=393;shot('05-plotter-mobile')
   br.close()
   print('PASS: exact SQLite restore/quarantine, closed ZIP restore and no outbox replay, exact source + saved secondary HTML after reload, canonical RRULE, extractive lecture review, notifications, loopback G-code preview and matching downloaded bytes; zero page errors/network requests outside fixture.')
 finally:
  proc.stdin.close();proc.wait(timeout=10);server.shutdown();preview.shutdown()
