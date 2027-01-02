"""Stage4 exact evidence/OmniChat production UI; actual local core, explicit synthetic provider result."""
import base64,functools,io,json,os,subprocess,sys,tempfile,threading,zipfile
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
here=Path(__file__).resolve().parents[1]
core=Path(os.environ.get('ASTRID_QA_CORE',here.parents[1]))
out=Path(os.environ.get('ASTRID_QA_OUT','/tmp/ast-stage4/verified'));out.mkdir(parents=True,exist_ok=True)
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
   # All 18 named assets, deterministic pure evidence selector, not arbitrary animation.
   titles=p.evaluate('Object.keys(window.AstridField.presence.titles)');assert len(titles)==18
   selector=p.evaluate("""()=>{let P=window.AstridField.presence;return [P.decide({visible:false,recording:true}),P.decide({visible:true,recording:true}),P.decide({visible:true,offline:true}),P.decide({visible:true,paused:true}),P.decide({visible:true,audio:true}),P.decide({visible:true,thinking:true}),...Object.values(P.events).map(receipt=>P.decide({visible:true,receipt}))]}""")
   assert set(selector)<=set(titles) and len(set(selector))>=16,selector
   # Source grounded reference editor; actual current source and local Review.
   get('Учёба').click();sid=p.get_by_label('Дисциплина тетради').input_value()
   source=rpc('entity.save',{'entity':{'kind':'Source','title':'QA учебный источник','body':'Формула силы: m*a, единица Н. Масса тела. Ускорение тела.'},'requestId':p.evaluate('crypto.randomUUID()')})['entity']
   get('Учёба').click();inside('Проверяемая формула и рубрика устного ответа')
   fill('ID другого учебного источника',source['id']);fill('Поисковая фраза эталона','Формула')
   get('Найти точные цитаты для эталона').click();get('Выбрать цитату 1').click()
   fill('Вопрос по проверяемому эталону','QA формула силы');fill('Эталонная формула','m*a');fill('Переменные через пробел','m a');fill('Единица из цитаты','Н')
   get('Сохранить упражнение с проверяемым эталоном').click();inside('Проверяемая формула и рубрика устного ответа')
   get('Открыть проверяемое упражнение').click();fill('Мой проверяемый ответ','a*m');fill('Моя единица проверяемой формулы','Н');get('Проверить по актуальному эталону').click();field.get_by_text('Точное алгебраическое равенство',exact=False).wait_for();shot('verified-formula')
   get('Сохранить результат формулы').click();field.get_by_text('Локальное повторение сохранено',exact=False).wait_for()
   reviews=rpc('entity.list',{'kind':'Review','subjectId':sid})['items'];assert len(reviews)==1 and reviews[0]['meta']['officialGrade'] is False
   # Capture current explicit view, review exact window digest before binding it.
   get('Мастерская').click();rpc('context.set',{'view':{'space':'workspace','tab':'Источник','documentId':source['id'],'selection':'Формула силы: m*a'},'requestId':p.evaluate('crypto.randomUUID()')})
   approve('Зафиксировать текущий экран для OmniChat')
   assert rpc('context.window.list')['items'][0]['view']['documentId']==source['id']
   rpc('model.configure',{'routes':{'chat':[{'id':'qa-local-model','provider':'qa-local','local':True,'tools':False,'ramMiB':0,'vramMiB':0,'timeoutSec':60}]},'requestId':p.evaluate('crypto.randomUUID()')})
   get('Поручения').click();inside('OmniChat · отдельный сеанс для ORBIT');fill('Название сеанса OmniChat','QA scoped plan');p.get_by_label('Провайдер OmniChat').select_option('qa-local');get('Создать отдельный сеанс').click();inside('OmniChat · отдельный сеанс для ORBIT')
   inside('Контекст и планы QA scoped plan');get('Проверить окно QA scoped plan').click();field.get_by_text('Только показанные ссылки',exact=False).wait_for()
   p.get_by_label('Разрешить контекст телефону QA scoped plan').check();approve('Привязать проверенный контекст QA scoped plan');inside('OmniChat · отдельный сеанс для ORBIT')
   inside('Контекст и планы QA scoped plan');approve('Разрешить черновики планов QA scoped plan');inside('OmniChat · отдельный сеанс для ORBIT')
   p.get_by_label('Использовать проверенный контекст QA scoped plan').check();p.get_by_label('Тип запроса QA scoped plan').select_option('plan');fill('Запрос OmniChat QA scoped plan','QA prepare a task');approve('Отправить запрос QA scoped plan');field.get_by_text('В очереди',exact=False).wait_for()
   session=rpc('voice.session.list')['items'][0];assert session['planMode'] and session['context']['available']
   with lock:
    fixture="from pathlib import Path;import sys,json;from core.adapters.storage import profile;from core.application.runtime import handle;p=Path(sys.argv[1]);dbctx=profile(p);db=dbctx.__enter__();c=handle(db,p,{'action':'voice.worker.claim'},internal=True)['claim'];assert c['context'] and not c['history'];plan={'title':'QA synthetic reviewed plan','steps':[{'tool':'calendar.create_event','args':{'title':'QA future fixture','start':'2027-01-05T10:00:00+03:00','end':'2027-01-05T11:00:00+03:00','timezone':'Europe/Moscow'}}]};r=handle(db,p,{'action':'voice.worker.finish','sessionId':c['session']['id'],'turnId':c['turn']['id'],'lease':c['lease'],'status':'completed','plan':plan,'provider':'qa-local','model':'qa-local-model'},internal=True);print(json.dumps(r));dbctx.__exit__(None,None,None)"
    a=subprocess.check_output([os.getenv('ASTRID_QA_PYTHON',sys.executable),'-c',fixture,str(profile)],cwd=core,env=env,text=True);assert json.loads(a)['applied']
   get('Обновить ответы QA scoped plan').click()
   field.get_by_role('heading',name='QA synthetic reviewed plan · pending',exact=True).wait_for()
   assert not rpc('plan.list')['items'];shot('omnichat-reviewed-plan')
   t=rpc('voice.turn.list',{'sessionId':session['id']})['items'][0]
   approve('Принять проверяемый план '+t['id'][:8]);assert len(rpc('plan.list')['items'])==1
   assert not attempts,attempts
   if errors:raise AssertionError(errors)
   print('PASS Stage4 verified assessment/current-window binding/reviewed plan and 18 named mascot states. Provider output explicitly synthetic; no external contacts.',flush=True)
   br.close()
 finally:
  proc.stdin.close();proc.wait(timeout=15);server.shutdown()
