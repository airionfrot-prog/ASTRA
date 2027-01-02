"""Production desktop UI; real SQLite, local selected OOXML and capture; no external model/account or physical mic."""
import base64,functools,hashlib,io,json,os,re,subprocess,sys,tempfile,threading,wave,zipfile
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright,expect
here=Path(__file__).resolve().parents[1];core=Path(os.environ.get('ASTRID_QA_CORE',here.parents[1]));out=Path(os.environ.get('ASTRID_QA_OUT','/tmp/ast-stage5/handoff'));out.mkdir(parents=True,exist_ok=True)
csp=json.loads((here/'src-tauri/tauri.conf.json').read_text())['app']['security']['csp']
class H(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def end_headers(self):self.send_header('Content-Security-Policy',csp);return super().end_headers()
with tempfile.TemporaryDirectory() as tmp:
 profile=Path(tmp)/'profile';profile.mkdir();init="from pathlib import Path;import sys;from core.api.desktop import serve;serve(Path(sys.argv[1]))"
 env=dict(os.environ);expected={}
 if os.getenv('ASTRID_REQUIRE_SETUP')=='1':
  # The graph is explicitly synthetic, not a released model. Only its known fixture bytes are verified.
  sys.path.insert(0,str(core));from tests.test_runtime_model_assets import fixture_graph,tokenizer_bytes
  assets=Path(tmp)/'synthetic-model';assets.mkdir();(assets/'model_quint8_avx2.onnx').write_bytes(fixture_graph());(assets/'tokenizer.json').write_bytes(tokenizer_bytes());expected={'model':hashlib.sha256((assets/'model_quint8_avx2.onnx').read_bytes()).hexdigest(),'tokenizer':hashlib.sha256((assets/'tokenizer.json').read_bytes()).hexdigest()};env.update(ASTRID_EMBEDDING_DIR=str(assets),ASTRID_EMBEDDING_VERSION='synthetic-stage5-test',ASTRID_TINYASR_ROOT=str(Path(tmp)/'empty-tiny'))
 proc=subprocess.Popen([os.getenv('ASTRID_QA_PYTHON',sys.executable),'-c',init,str(profile)],cwd=core,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf8',env=env)
 lock=threading.Lock()
 def call(data):
  with lock:
   proc.stdin.write(json.dumps(data,ensure_ascii=False)+'\n');proc.stdin.flush();line=proc.stdout.readline()
   if not line:raise RuntimeError('core died '+proc.stderr.read())
   return json.loads(line)
 def rpc(action,**args):return call({'op':'runtime','action':action,**args})
 def save(kind,title,**other):
  import uuid
  return rpc('entity.save',entity={'kind':kind,'title':title,**other},requestId=str(uuid.uuid4()))['entity']
 server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=str(here/'dist')));threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  today=call({'action':'day','date':''})['today'];less=call({'action':'add','date':today,'title':'Контрольная учебная пара','room':'317','start':'10:00','end':'11:30'});assert less['entries'],less
  lesson=less['entries'][0]['id'];project=save('Project','Тестовый проект учебного занятия',meta={});
  with sync_playwright() as pw:
   br=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']);ctx=br.new_context(viewport={'width':1440,'height':900},locale='ru-RU',permissions=['microphone'],accept_downloads=True);p=ctx.new_page();p.set_default_timeout(15000);errors=[];external=[];p.on('pageerror',lambda e:errors.append(str(e)));base='http://127.0.0.1:'+str(server.server_port)
   def route(r):
    if r.request.url.startswith(base+'/') or r.request.url.startswith(('data:','blob:')):r.continue_()
    else:external.append(r.request.url);r.abort()
   p.route('**/*',route);p.expose_binding('__astridInvoke',lambda source,cmd,args:call(args['request']));p.add_init_script("window.__TAURI_INTERNALS__={invoke:(c,a)=>window.__astridInvoke(c,a)}")
   def tab(name):p.locator('.frid-rail').get_by_role('button',name=name,exact=True).click()
   def button(name):return p.locator('astrid-field').get_by_role('button',name=name,exact=True)
   def text(name):return p.locator('astrid-field').get_by_text(name,exact=False)
   def approve(name):p.once('dialog',lambda a:a.accept());button(name).click()
   def shot(name):p.screenshot(path=str(out/(name+'.png')))
   def notes():
    tab('Календарь');p.locator('.legacySchedule').wait_for();legacy=p.locator('.legacySchedule');
    if not legacy.get_attribute('open'):legacy.locator('summary').first.click()
    event=legacy.locator('details[id="'+lesson+'"]');event.wait_for()
    if event.get_attribute('open') is None:event.locator('summary').first.click()
    return event
   p.goto(base,wait_until='networkidle');p.get_by_role('heading',name='Чем займёмся?').wait_for()
   # Direct settings, not the former localStorage draft controls. Core setup may be unavailable on standalone product-only test.
   tab('Настройки');text('Готовность рабочего места').wait_for();(p.locator('astrid-field').get_by_text('Подробная диагностика компонентов',exact=True).click(),p.locator('astrid-field [data-setup-id]').first.wait_for(timeout=15000)) if os.getenv('ASTRID_REQUIRE_SETUP')=='1' else None
   assert p.get_by_text('Черновик политики',exact=False).count()==0
   text('Маршрутизация моделей').wait_for();shot('01-system')
   if expected:
    report=rpc('system.setup');assert report['selfCheck']['fts5'] and not report['selfCheck']['externalServicesTested'];assert str(profile) not in json.dumps(report);assert rpc('model.assets.get')['items'][0]['status']=='unverified'
    fold=p.locator('astrid-field').get_by_text('Локальные модели · проверка весов',exact=True);fold.click();p.get_by_label('SHA-256 embedding / model').fill('0'*64);p.get_by_label('SHA-256 embedding / tokenizer').fill(expected['tokenizer']);approve('Проверить локальные веса embedding');text('Подтверждения нет').wait_for();assert rpc('model.assets.get')['items'][0]['status']!='ready';fold.click();p.get_by_label('SHA-256 embedding / model').fill(expected['model']);p.get_by_label('SHA-256 embedding / tokenizer').fill(expected['tokenizer']);approve('Проверить локальные веса embedding');text('Контрольные суммы подтверждены').wait_for();assert rpc('model.assets.get')['items'][0]['status']=='ready';fold.click();shot('01b-verified-model-fixture');approve('Отозвать проверку embedding');text('Отметка отозвана').wait_for();assert rpc('model.assets.get')['items'][0]['status']=='unverified' and (assets/'model_quint8_avx2.onnx').is_file()

   # Rich-note autosave is local, preserved on reload; explicitly save a new immutable core revision.
   ev=notes();ev.get_by_role('button',name='Создать конспект',exact=True).click();p.locator('#note-title').fill('Рабочий черновик');p.locator('[aria-label="Текст конспекта"]').fill('Точная учебная фраза 1');p.get_by_text('Локальный черновик сохранён',exact=False).wait_for();assert not call({'action':'materials','lesson':lesson})['items']
   p.reload(wait_until='networkidle');ev=notes();ev.get_by_role('button',name='Создать конспект',exact=True).click();p.get_by_text('Незавершённый локальный черновик',exact=True).wait_for();shot('02-draft-recovery');p.get_by_role('button',name='Восстановить черновик',exact=True).click();assert p.locator('#note-title').input_value()=='Рабочий черновик';assert 'Точная учебная фраза 1' in p.locator('[aria-label="Текст конспекта"]').inner_text();p.get_by_role('button',name='Сохранить новую редакцию').click();ev.get_by_role('button',name='Открыть конспект').wait_for();assert len(call({'action':'materials','lesson':lesson})['items'])==1
   # A second writer changes the base while an earlier local draft exists; no silent overwrite.
   ev.get_by_role('button',name='Открыть конспект').click();p.get_by_role('button',name='Редактировать копию').click();p.locator('#note-title').fill('Локальная конкурирующая версия');p.get_by_text('Локальный черновик сохранён',exact=False).wait_for();p.get_by_role('button',name='Закрыть редактор').click();p.locator('dialog[open]').get_by_role('button',name='Закрыть',exact=True).click();item=call({'action':'materials','lesson':lesson})['items'][0];wrapper=json.loads(call({'action':'read_text','lesson':lesson,'item':item['id']})['doc']);wrapper['title']='Подтверждённая внешняя редакция';saved=call({'action':'save_doc','lesson':lesson,'base':item['id'],'source':item['source'] or '','doc':json.dumps(wrapper,ensure_ascii=False)});assert len(saved['items'])==2
   p.reload(wait_until='networkidle');ev=notes();ev.get_by_role('button',name='Открыть конспект').click();p.get_by_role('button',name='Редактировать копию').click();p.get_by_text('Автоматически заменять актуальную версию нельзя',exact=False).wait_for();assert not p.get_by_role('button',name='Восстановить черновик').is_enabled();
   with p.expect_download() as stale:p.get_by_role('button',name='Скачать сохранённый черновик').click()
   assert json.loads(Path(stale.value.path()).read_bytes())['wrapper']['title']=='Локальная конкурирующая версия';shot('02b-stale-draft');p.once('dialog',lambda a:a.accept());p.get_by_role('button',name='Удалить локальный черновик').click();p.get_by_role('button',name='Закрыть редактор').click();p.locator('dialog[open]').get_by_role('button',name='Закрыть',exact=True).click()

   # Start from real app Documents route; save and recover Office draft, then edit exact package bytes.
   tab('Материалы');p.locator('.wsLinks').get_by_role('button',name='Документы',exact=True).click();p.get_by_label('Название файла Office',exact=True).wait_for();p.get_by_label('Название файла Office',exact=True).fill('Незавершённый пакет')
   p.get_by_label('Колонтитул сверху',exact=True).fill('Учебный заголовок');text('Локальный черновик структуры сохранён').wait_for();p.reload(wait_until='networkidle');tab('Материалы');p.locator('.wsLinks').get_by_role('button',name='Документы',exact=True).click();button('Восстановить структуру Office').wait_for();shot('03-office-recovery');button('Восстановить структуру Office').click();assert p.get_by_label('Название файла Office',exact=True).input_value()=='Незавершённый пакет';assert p.get_by_label('Колонтитул сверху',exact=True).input_value()=='Учебный заголовок'
   p.locator('astrid-field').get_by_text('Расширенный JSON: точное оформление',exact=True).click();spec={'format':'docx','title':'Актуальный документ','font':'Times New Roman','palette':'mono','sections':[{'title':'Учебный раздел','blocks':[{'type':'paragraph','text':'ОРИГИНАЛЬНЫЙ ФРАГМЕНТ','style':'Normal','align':'left'}]}]};p.get_by_label('JSON структура Office',exact=True).fill(json.dumps(spec,ensure_ascii=False));button('Применить JSON структуры').click();approve('Создать и сохранить настоящий Office');text('Проверен пакет').wait_for();button('Открыть точную правку').click();p.get_by_label('Точный текстовый фрагмент').wait_for();sel=p.get_by_label('Точный текстовый фрагмент');idx=next(i for i,v in enumerate(sel.locator('option').all_text_contents()) if 'ОРИГИНАЛЬНЫЙ ФРАГМЕНТ' in v);sel.select_option(index=idx);p.get_by_label('Новый текст выбранного фрагмента').fill('АКТУАЛЬНАЯ ВЕРСИЯ');button('Сохранить правку Office').click();text('Сохранена новая версия').wait_for();button('Файлы и веб').click();text('Текущая версия 2').wait_for();approve('В общую библиотеку');text('Проверена актуальная версия').wait_for();files=rpc('entity.list',kind='File',limit=100)['items'];actual=next(o for o in files if o['title']=='Актуальный документ.docx');assert actual['private'] and actual['meta']['localVersion']==2,actual
   stat=call({'op':'asset','action':'stat','ref':actual['meta']['assetRef']});data=b''.join(base64.b64decode(call({'op':'asset','action':'get','ref':actual['meta']['assetRef'],'part':k})) for k in range((stat['size']+768*1024-1)//(768*1024)));assert hashlib.sha256(data).hexdigest()==actual['meta']['sha256'];assert 'АКТУАЛЬНАЯ ВЕРСИЯ' in zipfile.ZipFile(io.BytesIO(data)).read('word/document.xml').decode('utf8');
   button('Открыть общую карточку и проект').click();p.get_by_label('Проект объекта',exact=True).select_option(project['id']);approve('Сохранить связь с проектом');button('Открыть связанный проект').wait_for();assert rpc('entity.get',id=actual['id'])['entity']['meta']['projectId']==project['id'];button('Открыть связанный проект').click();text('Материалы и задачи проекта').wait_for();shot('04-project-file');button('Закрыть').click()
   # Real import/sync of a synthetic original recording linked to same project.
   button('Запись').click();b=io.BytesIO();
   with wave.open(b,'wb') as w:w.setparams((1,2,8000,0,'NONE','not compressed'));w.writeframes(b'\0\0'*8000)
   p.get_by_label('Импорт аудио',exact=True).set_input_files({'name':'QA-stage5.wav','mimeType':'audio/wav','buffer':b.getvalue()});button('История').click();text('QA-stage5').wait_for();p.locator('astrid-field').get_by_role('button',name='QA-stage5.wav',exact=False).first.click();button('Синхронизировать оригинал и фрагменты').click();text('Проверен оригинал').wait_for();button('Открыть общую карточку и проект').click();p.get_by_label('Проект объекта',exact=True).select_option(project['id']);approve('Сохранить связь с проектом');button('Открыть связанный проект').click();text('Запись · QA-stage5').wait_for();shot('05-project-record');button('Закрыть').click();
   # Home composer leads to actual OmniChat with exact unsubmitted draft; no model communication.
   tab('Обзор');p.locator('#frid-query').fill('Тестовый запрос из проекта');p.locator('.frid-composer').get_by_role('button',name='Астрид',exact=True).click();text('Черновик с рабочего стола').wait_for();text('Тестовый запрос из проекта').wait_for();assert not rpc('voice.session.list')['items'];shot('06-omnichat')
   # Explicit local plan/tool proposal: real Office action, no LLM provider.
   p.get_by_label('Инструмент',exact=True).select_option('office.author');p.get_by_label('Параметры JSON',exact=True).fill(json.dumps({'spec':{**spec,'title':'Результат штатного поручения'}},ensure_ascii=False));button('Поставить в очередь').click();button('Принять изменение').wait_for();button('Принять изменение').click()
   import time
   until=time.monotonic()+15;done=None
   while time.monotonic()<until:
    rows=rpc('run.list',limit=100)['items'];done=next((x for x in rows if x['tool']=='office.author' and x['state']=='completed'),None)
    if done:break
    time.sleep(.25)
   assert done,rows;button('Обновить').click();p.locator('astrid-field').get_by_text('Файлы из завершённых поручений',exact=True).click();p.locator('astrid-field').get_by_role('button',name='Открыть результат Office',exact=False).click();p.locator('astrid-field').get_by_role('button',name='Скачать проверенный файл v1').wait_for();
   with p.expect_download() as downloaded:button('Скачать проверенный файл v1').click()
   assert hashlib.sha256(Path(downloaded.value.path()).read_bytes()).hexdigest()==done['result']['digest'];f=rpc('entity.get',id=done['result']['artifactId'])['entity'];assert f['private'];shot('06b-agent-result');button('Закрыть').click()
   # Explicit PDF context has actual durable text source, and the prepared result opens the selected original page.
   button('Мастерская').click();button('PDF').click();from reportlab.pdfgen import canvas
   pdf=io.BytesIO();cv=canvas.Canvas(pdf);cv.drawString(40,700,'Synthetic page one');cv.showPage();cv.drawString(40,700,'Verified geometry page two');cv.save();p.get_by_label('Открыть локальный PDF',exact=True).set_input_files({'name':'QA-context.pdf','mimeType':'application/pdf','buffer':pdf.getvalue()});p.get_by_label('Номер страницы').fill('2');button('Перейти на страницу').click();expect(p.get_by_label('Текст страницы',exact=True)).to_have_value(re.compile('Verified geometry'));approve('В контекст агента');text('Переданы страница и выбранный текст').wait_for();context=rpc('context.get');target=context['view']['documentId'];evidence=rpc('source.extract',sourceIds=[target],query='geometry',page=2,limit=1);assert evidence['items'] and 'geometry' in evidence['items'][0]['citation']['quote'];button('Поручения').click();p.get_by_label('Инструмент',exact=True).select_option('pdf.open_page');p.get_by_label('Параметры JSON',exact=True).fill(json.dumps({'id':target,'page':2}));button('Поставить в очередь').click();until=time.monotonic()+10;done2=None
   while time.monotonic()<until:
    rows=rpc('run.list',limit=100)['items'];done2=next((x for x in rows if x['tool']=='pdf.open_page' and x['state']=='completed'),None)
    if done2:break
    time.sleep(.2)
   assert done2,rows;button('Обновить').click();p.locator('astrid-field').get_by_text('Файлы из завершённых поручений',exact=True).click();button('Открыть файл поручения · с. 2').click();expect(p.get_by_label('Текст страницы',exact=True)).to_have_value(re.compile('Verified geometry'));assert p.get_by_label('Номер страницы').input_value()=='2';shot('06c-pdf-prepared-result')


   # All four primary system routes point to real field controls; check narrow viewport and theme.
   tab('Настройки');text('Готовность рабочего места').wait_for();p.get_by_label('Тема',exact=True).select_option('light');assert p.locator('html').get_attribute('data-astrid-theme')=='light';p.set_viewport_size({'width':390,'height':844});p.wait_for_timeout(300);assert p.evaluate('document.documentElement.scrollWidth')<=393;shot('07-system-mobile');assert not errors,errors;assert not external,external
   print('PASS stage5 exact profile: direct system/Office/OmniChat, local rich note + Office draft recovery after reload and stale-base rejection, private actual latest DOCX SHA, linked project/file/recording, unsubmitted home prompt, actual owner-confirmed Office tool result verified by downloaded SHA, exact selected PDF page reopened from verified tool result, 390px/light, no JS/network errors',flush=True);br.close()
 finally:
  server.shutdown();proc.stdin.close();proc.wait(timeout=15)
