"""Production desktop, actual SQLite/core, synthetic TDLib transport, no network/credentials.
Guest isolation is tested with the exact native Tauri CSP sent as an HTTP header."""
import base64,functools,io,json,os,subprocess,sys,tempfile,threading,zipfile
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
here=Path(__file__).resolve().parents[1]
core=Path(os.environ.get('ASTRID_QA_CORE',here.parents[1]))
out=Path(os.environ.get('ASTRID_QA_OUT','/tmp/ast-product3/qa'));out.mkdir(parents=True,exist_ok=True)
csp=json.loads((here/'src-tauri/tauri.conf.json').read_text())['app']['security']['csp']
class H(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def end_headers(self):
  self.send_header('Content-Security-Policy',csp);return super().end_headers()
with tempfile.TemporaryDirectory() as tmp:
 tmp=Path(tmp);profile=tmp/'profile';profile.mkdir();project=tmp/'project';project.mkdir();(project/'qa.py').write_text('raise RuntimeError("not executed")\n');(project/'broken.py').write_text('def broken(\n')
 env={**os.environ,'ASTRID_PROJECT_ROOT':str(project)}
 init="from pathlib import Path;import sys;from core.api.desktop import serve;from core.application import telegram_personal as t;from tests.test_telegram_personal import Fixture; f=Fixture();p=Path(sys.argv[1]);s=t.Session(p,f);f.folder=s.files;t.CLIENTS[str(p.resolve())]=s;serve(p)"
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
   # Actual local console; shell/path escape is additionally covered by Python tests.
   get('Мастерская').click();get('Код и версии').click();inside('Локальная консоль проекта');p.get_by_label('Команда проекта',exact=True).select_option('python.syntax');approve('Выполнить разрешённую команду');field.get_by_text('Проверено 1 · ошибок 1 · пропущено 0',exact=True).wait_for();field.get_by_text('SYNTAX broken.py:',exact=False).wait_for();shot('22-project-console')
   get('← К мастерской').click();get('Файлы и веб').click();field.get_by_text('Официальный live browser в этом интерфейсе не обнаружен.',exact=False).wait_for();shot('23-browser-contract')
   get('← К мастерской').click();get('HTML').click();inside('Изолированный JavaScript')
   # Direct guest tests exercise executable boundary under the native CSP.
   tests=["({}).constructor.constructor('return [typeof window,typeof fetch,typeof require,typeof __TAURI_INTERNALS__,typeof Worker].join(\",\")')()", 'resources["q.txt"]', 'while(true){}', 'new ArrayBuffer(64*1024*1024)', 'import("https://example.invalid/module.js")']
   expression="""async tests=>{let A=window.AstridField;await A.ensureGuest();let res={};res.escape=await A.guestRun(tests[0],{});res.file=await A.guestRun(tests[1],{"q.txt":"1; throw new Error(1)"});for(let [name,code] of [["loop",tests[2]],["heap",tests[3]],["import",tests[4]]]){let start=performance.now();try{await A.guestRun(code,{});res[name]=false}catch(e){res[name]=performance.now()-start}}return res}"""
   result=p.evaluate(expression,tests);assert result['escape']=='undefined,undefined,undefined,undefined,undefined',result;assert result['file']=='1; throw new Error(1)';assert all(0<result[k]<4000 for k in ('loop','heap','import')),result;assert not attempts,attempts
   fill('JavaScript в песочнице','21*2');approve('Запустить только этот скрипт');field.get_by_text('42',exact=True).wait_for();shot('24-guest-native-policy')
   # Canonical RRULE dates.
   get('Органайзер').click();inside('Расширенные правила повторения RRULE')
   fill('Название серии RRULE','QA monthly');fill('Правило RRULE','FREQ=MONTHLY;BYDAY=MO;BYSETPOS=1;COUNT=3');fill('Начало RRULE','2027-01-04T10:00');get('Сохранить расширенную серию').click();inside('Расширенные правила повторения RRULE');fill('Конец просмотра QA monthly','2027-04-01');get('Предпросмотр RRULE QA monthly').click();get('Создать выбранные вхождения RRULE').wait_for();assert p.get_by_label('Вхождение',exact=False).count()==3
   approve('Создать выбранные вхождения RRULE');field.get_by_text('Создано 3',exact=False).wait_for();shot('25-rrule')
   # Separate conversation: actual queued turn, fixture worker receipt, no old DSH history.
   rpc('model.configure',{'routes':{'chat':[{'id':'qa-local-model','provider':'qa-local','local':True,'tools':False,'ramMiB':0,'vramMiB':0,'timeoutSec':60}]},'requestId':p.evaluate('crypto.randomUUID()')})
   get('Поручения').click();inside('OmniChat · отдельный сеанс для ORBIT');fill('Название сеанса OmniChat','QA local companion');p.get_by_label('Провайдер OmniChat').select_option('qa-local');get('Создать отдельный сеанс').click();inside('OmniChat · отдельный сеанс для ORBIT');approve('Разрешить мобильный доступ QA local companion');inside('OmniChat · отдельный сеанс для ORBIT');fill('Запрос OmniChat QA local companion','QA current question');approve('Отправить запрос QA local companion');field.get_by_text('В очереди',exact=False).wait_for()
   session=rpc('voice.session.list')['items'][0];assert session['shared'] and session['localOnly']
   with lock:
    fixture="from pathlib import Path;import sys,json;from core.adapters.storage import profile;from core.application.runtime import handle;p=Path(sys.argv[1]);dbctx=profile(p);db=dbctx.__enter__();c=handle(db,p,{'action':'voice.worker.claim'},internal=True)['claim'];assert not c['history'];r=handle(db,p,{'action':'voice.worker.finish','sessionId':c['session']['id'],'turnId':c['turn']['id'],'lease':c['lease'],'status':'completed','answer':'QA synthetic worker answer','provider':'qa-local','model':'qa-local-model'},internal=True);print(json.dumps(r));dbctx.__exit__(None,None,None)"
    a=subprocess.check_output([os.getenv('ASTRID_QA_PYTHON',sys.executable),'-c',fixture,str(profile)],cwd=core,env=env,text=True);assert json.loads(a)['applied']
   get('Обновить ответы QA local companion').click();field.get_by_text('QA synthetic worker answer',exact=True).wait_for();shot('26-omnichat')
   approve('Отозвать мобильный доступ QA local companion');assert rpc('voice.session.list')['items'][0]['shared'] is False
   # Only explicit chosen source-bound cards export.
   get('Учёба').click();subject=p.get_by_label('Дисциплина тетради').input_value();save('Question','QA учебная карточка',{'subjectId':subject,'answer':'Тестовый эталон','sourceLabel':'QA источник, с.1'})
   get('Учёба').click();inside('Карточки для телефона и часов');p.get_by_label('Включить офлайн QA учебная карточка').check()
   with p.expect_download() as dl:get('Скачать выбранную колоду ORBIT').click()
   deck=json.loads(Path(dl.value.path()).read_text());assert deck['schema']=='astrid-drill-v1' and len(deck['cards'])==1 and deck['cards'][0]['answer']=='Тестовый эталон';shot('27-orbit-deck')
   # Synthetic TDLib official DTOs. UI never contacts Telegram and all imported content remains private.
   get('Система').click();inside('Личный Telegram · TDLib');get('Открыть управление авторизацией').click();approve('Показать список названий чатов');approve('Выбрать Allowed fixture');approve('Прочитать выбранный чат Allowed fixture');field.get_by_text('QA private source',exact=True).wait_for();approve('Сохранить сообщение и документ');field.get_by_text('Сохранено в личной библиотеке',exact=False).wait_for();private_sources=rpc('entity.list',{'kind':'Source','query':'QA private source'})['items'];assert len(private_sources)==1 and private_sources[0]['private'];assert private_sources[0]['id'] not in {i['id'] for i in rpc('memory.search',{'query':'QA private source'})['items']}
   fill('Текст для Allowed fixture','QA exact recipient');approve('Подготовить точный черновик');approve('Отправить подтверждённое сообщение');field.get_by_text('Статус: pending',exact=False).wait_for();get('Проверить квитанцию отправки').click();field.get_by_text('Фактический статус: sent',exact=True).wait_for();shot('28-telegram-fixture')
   # Actual document UI: explicitly choose imported binary, exact private status and content hash, then approve.
   get('Выбрать документ из библиотеки').click()
   files=rpc('entity.list',{'kind':'File','query':'qa.txt'})['items'];assert len(files)==1 and files[0]['private']
   p.get_by_label('Документ для Allowed fixture').select_option(files[0]['id'])
   fill('Текст для Allowed fixture','QA attachment caption');approve('Подготовить точный черновик')
   field.get_by_text(files[0]['meta']['sha256'],exact=True).wait_for();field.locator('p',has_text='закрытый материал').wait_for()
   approve('Отправить подтверждённое сообщение');field.get_by_text('Статус: pending',exact=False).wait_for()
   get('Проверить квитанцию отправки').click();field.get_by_text('Фактический статус: sent',exact=True).wait_for();shot('28b-telegram-document-fixture')
   inside('Защищённое хранилище учётных данных');field.get_by_text('Токен write-only',exact=False).wait_for();shot('29-keychain-status')
   assert not attempts,attempts
   if errors:raise AssertionError(errors)
   print('PASS iteration3: actual scoped project process/UI, official browser availability, native-CSP guest escape/import/loop/heap, RRULE, isolated OmniChat turn IDs, offline card export, TDLib synthetic selected-chat/import/recipient/receipt UI and keychain status. No outside network.',flush=True)
   br.close()
 finally:
  proc.stdin.close();proc.wait(timeout=15);server.shutdown()
