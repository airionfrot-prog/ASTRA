"""Local visual-only DSH chat fixture. No external model, keys or personal data."""
from pathlib import Path
import os,subprocess,re,time,select,signal,json,threading,contextlib,tempfile,sys
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2];CORE=ROOT/'astrid';PY=os.environ.get('ASTRID_TEST_PYTHON',sys.executable);DSH=os.environ.get('ASTRID_DSH_CLI','dsh');CHROMIUM=os.environ.get('ASTRID_TEST_CHROMIUM')
# The profile and fake key exist only within a new disposable directory. No real API credentials are inherited.
with tempfile.TemporaryDirectory(prefix='astrid-current-orbit-stream-') as name:
 Q=Path(name);OUT=Path(os.environ.get('ASTRID_CHAT_QA_OUT',str(Q/'captures')));OUT.mkdir(parents=True,exist_ok=True)
 workspace=Q/'QA-workspace';workspace.mkdir();packs=Q/'packs';packs.mkdir()
 env={k:v for k,v in os.environ.items() if not re.search(r'(API_KEY|AUTH_TOKEN|ACCESS_TOKEN|SECRET|DSH_HOME)',k,re.I)}
 env.update(DSH_HOME=str(Q/'dshhome'),NO_PROXY='localhost,127.0.0.1',ASTRID_ROOT=str(CORE),ASTRID_DATA_DIR=str(Q/'stream-data'),ASTRID_PYTHON=str(PY),ASTRID_QA_FIXTURE_KEY='local-visual-only-not-a-real-key')
 for plugin in sorted((ROOT/'harness-plugins').glob('dsh-astrid*')):
  subprocess.run(['npm','pack','--ignore-scripts','--silent','--pack-destination',str(packs)],cwd=plugin,env=env,stdout=subprocess.DEVNULL,check=True)
 subprocess.run([str(DSH),'--profile','selected','--from-default-profile','web','--dump-config'],env=env,stdout=subprocess.DEVNULL,check=True)
 subprocess.run([str(DSH),'plugin','--profile','selected','add',*map(str,sorted(packs.glob('*.tgz')))],env=env,stdout=subprocess.DEVNULL,check=True)
 chunks=[
  'Это **локальная QA-модель (fixture)**: заранее заданный текст, не ответ настоящего ИИ.\n\n',
  '## Как будет выглядеть конспект\n\n',
  'Сначала выделим главное. Затем соберём понятную структуру для повторения.\n\n',
  '### План работы\n\n',
  '1. **Термины.** Выписать определения и ключевые понятия.\n',
  '2. **Связи.** Добавить краткое объяснение и небольшую схему.\n',
  '3. **Самопроверка.** Составить три контрольных вопроса.\n\n',
  '### Пример итогового блока\n\n',
  '> Главное — понимать материал, а не только запоминать формулировки.\n\n',
  'В конце конспекта можно отметить тему, источник и вопросы, которые нужно повторить.\n\n',
  '*Демонстрация интерфейса и потоковой передачи завершена.*'
 ]
 requests=[];started=threading.Event();finished=threading.Event()
 class Fixture(BaseHTTPRequestHandler):
  def log_message(self,*a):pass
  def do_GET(self):
   if self.path.rstrip('/')=='/v1/models':
    body=json.dumps({'object':'list','data':[{'id':'qa-visual-stream','object':'model','owned_by':'local-fixture'}]}).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
   else:self.send_error(404)
  def do_POST(self):
   if self.path.rstrip('/')!='/v1/chat/completions':self.send_error(404);return
   body=json.loads(self.rfile.read(int(self.headers['content-length'])));requests.append({'path':self.path,'model':body.get('model'),'stream':body.get('stream'),'messageCount':len(body.get('messages',[]))});assert body.get('model')=='qa-visual-stream'
   if not body.get('stream'):
    answer={'id':'chatcmpl-qa','object':'chat.completion','created':int(time.time()),'model':'qa-visual-stream','choices':[{'index':0,'message':{'role':'assistant','content':'Локальная QA-модель (fixture)'},'finish_reason':'stop'}],'usage':{'prompt_tokens':5,'completion_tokens':5,'total_tokens':10}}
    data=json.dumps(answer,ensure_ascii=False).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
   self.send_response(200);self.send_header('Content-Type','text/event-stream; charset=utf-8');self.send_header('Cache-Control','no-cache');self.send_header('Connection','close');self.end_headers()
   def event(delta,finish=None,choices=True,usage=None):
    x={'id':'chatcmpl-qa','object':'chat.completion.chunk','created':int(time.time()),'model':'qa-visual-stream','choices':[{'index':0,'delta':delta,'finish_reason':finish}] if choices else []}
    if usage:x['usage']=usage
    self.wfile.write(('data: '+json.dumps(x,ensure_ascii=False)+'\n\n').encode());self.wfile.flush()
   try:
    started.set();event({'role':'assistant','content':''});time.sleep(.4)
    for text in chunks:event({'content':text});time.sleep(.85)
    event({},'stop');event({},choices=False,usage={'prompt_tokens':70,'completion_tokens':155,'total_tokens':225});self.wfile.write(b'data: [DONE]\n\n');self.wfile.flush();finished.set()
   except (BrokenPipeError,ConnectionResetError):pass
 fixture=ThreadingHTTPServer(('127.0.0.1',0),Fixture);threading.Thread(target=fixture.serve_forever,daemon=True).start()
 patch=Q/'dshhome/profiles/selected/cordis.patch.yml';old=patch.read_text();port=fixture.server_port
 patch.write_text(re.sub(r'(?m)^\s*\[\]\s*$', '', old)+f'''\n# QA-only local provider — never a production setting\n- id: llm-pi-ai\n  name: '@deepseek-ai/dsh-llm-pi-ai'\n  config:\n    providers:\n      qa-fixture:\n        displayName: 'Локальная QA-модель (fixture)'\n        apiKeyEnv: ASTRID_QA_FIXTURE_KEY\n        api: openai-completions\n        baseURL: 'http://127.0.0.1:{port}/v1'\n        models:\n          - id: qa-visual-stream\n            name: 'Локальная QA-модель (fixture)'\n            contextWindow: 16384\n            maxTokens: 4096\n            reasoningEfforts: false\n- id: agent-default-model\n  name: '@deepseek-ai/dsh-agent-default-model'\n  config:\n    provider: qa-fixture\n    model: qa-visual-stream\n''')
 t=subprocess.Popen([str(DSH),'--profile','selected','--no-open','--host','127.0.0.1','--port','0'],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,start_new_session=True)
 try:
  url=None
  for i in range(90):
   r,_,_=select.select([t.stdout],[],[],1)
   if r:
    line=t.stdout.readline(); m=re.search(r'dsh web: (http://[^\s]+)',line)
    if m:url=m[1];break
    print('server',line.rstrip()[:250],flush=True)
   if t.poll() is not None:break
  assert url,'DSH boot failed'
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path=CHROMIUM,args=['--no-sandbox','--disable-dev-shm-usage','--no-proxy-server']);c=b.new_context(viewport={'width':1440,'height':900},color_scheme='dark',locale='ru-RU',reduced_motion='reduce');p=c.new_page();es=[];warn=[];p.on('pageerror',lambda e:es.append(str(e)));p.on('console',lambda m:warn.append(m.text[:250]) if m.type=='error' else None);p.goto(url,wait_until='domcontentloaded');p.wait_for_timeout(1700)
   def dismiss_optional():
    # Use the actual Close/Continue controls of the optional first-use prompts.
    # Never click sign-in or supply real credentials in this local-only profile.
    for _ in range(6):
     for match in (re.compile('^(Продолжить|Continue)$'),re.compile('^(Закрыть|Close)$')):
      for button in reversed(p.get_by_role('button',name=match).all()):
       if button.is_visible():
        try:button.click(timeout=1200)
        except Exception:pass
        break
     p.wait_for_timeout(350)
   dismiss_optional();p.locator('.astrid-frid-welcome').wait_for(timeout=15000);p.wait_for_timeout(500)
   # Native new session control, not DOM message injection. Ensure disposable workspace selected.
   add=p.get_by_role('button',name=re.compile('Добавить рабочее пространство|Add workspace',re.I))
   composer=p.locator('[data-composer-card] [contenteditable=true]')
   if (not composer.count() or not composer.last.is_editable(timeout=1500)) and add.count():
    add.first.click();p.wait_for_timeout(500);edit=p.get_by_role('button',name=re.compile('Изменить путь|Edit path',re.I));edit.first.click();p.wait_for_timeout(150);inp=p.get_by_role('textbox',name=re.compile('Изменить путь|Edit path',re.I));inp.fill(str(workspace));inp.press('Enter');p.wait_for_timeout(700);p.get_by_role('button',name=re.compile('^Открыть$|^Open$')).last.click();p.wait_for_timeout(900)
   plus=p.locator('.astrid-sdk-rail button[aria-label="Новый чат"]');
   if plus.count():plus.click();p.wait_for_timeout(600)
   print('Pre-send composer:',p.locator('[data-composer-card]').inner_text(),flush=True)
   # If default selection has not landed, use the actual native model picker.
   if 'Локальная QA-модель' not in p.locator('[data-composer-card]').inner_text():
    model=p.get_by_role('button',name=re.compile('Выберите модель|Select model',re.I))
    if model.count():model.last.click();p.wait_for_timeout(500);print('Model menu:',p.locator('body').inner_text()[-1500:],flush=True);candidate=p.get_by_text('Локальная QA-модель (fixture)',exact=True);candidate.last.click();p.wait_for_timeout(500)
   assert 'Локальная QA-модель' in p.locator('[data-composer-card]').inner_text(),'Fixture is not selected; do not send'
   p.locator('[data-composer-card] [contenteditable=true]').last.fill('Покажи, как будет выглядеть конспект. Это локальный тест интерфейса, без реального ИИ.');p.wait_for_timeout(300);p.screenshot(path=str(OUT/'chat-qa-before-send.png'))
   send=p.get_by_role('button',name=re.compile('Отправить сообщение|Send message',re.I)).last;assert send.is_enabled();send.click();
   assert started.wait(25),('No local stream request',requests,p.locator('body').inner_text()[-1500:]);p.get_by_text('заранее заданный текст',exact=False).last.wait_for(timeout=15000);p.wait_for_timeout(200);assert not finished.is_set();status=p.locator('[data-chat-running]');status.get_by_text('Астрид обдумывает',exact=False).last.wait_for(timeout=5000);assert 'Глубокое погружение' not in status.inner_text();assert status.get_by_role('status').inner_text()=='Астрид обдумывает';p.wait_for_timeout(1200);assert 'Астрид обдумывает ·' in status.inner_text();p.screenshot(path=str(OUT/'chat-qa-streaming-1440.png'));print('STREAMING screenshot; real fixture request',requests,flush=True)
   p.get_by_text('Демонстрация интерфейса и потоковой передачи завершена.',exact=False).last.wait_for(timeout=30000);p.wait_for_timeout(1000);assert finished.is_set();p.set_viewport_size({'width':1440,'height':1000});p.wait_for_timeout(400);p.screenshot(path=str(OUT/'chat-qa-final-1440.png'));print('FINAL screenshot',flush=True)
   p.set_viewport_size({'width':390,'height':844});p.wait_for_timeout(500);p.screenshot(path=str(OUT/'chat-qa-final-390.png'));assert p.evaluate('document.documentElement.scrollWidth')<=393;print('Mobile chat width OK',flush=True)
   print('Actual local requests:',requests,'page errors',es,'console errors',warn,flush=True);assert requests and not es and not warn;b.close();print('PASS local deterministic SSE and real native chat CURRENT/ORBIT',flush=True)
 finally:
  with contextlib.suppress(Exception):os.killpg(t.pid,signal.SIGTERM)
  patch.write_text(old);fixture.shutdown()
