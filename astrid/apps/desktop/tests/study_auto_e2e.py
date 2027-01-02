"""Production ASTRID Study/Record/Organizer, real local SQLite and PDF pages.
Synthetic audio and text are explicitly fixtures; no STT or external provider.
"""
import base64,functools,hashlib,io,json,os,subprocess,sys,tempfile,threading,time,wave
from pathlib import Path
from uuid import uuid4
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright,expect
here=Path(__file__).resolve().parents[1]
core=Path(os.environ.get('ASTRID_QA_CORE',here.parents[1]))
out=Path(os.environ.get('ASTRID_QA_OUT','/tmp/ast-study-auto-ui'));out.mkdir(parents=True,exist_ok=True)
csp=json.loads((here/'src-tauri/tauri.conf.json').read_text())['app']['security']['csp']
class H(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def end_headers(self):self.send_header('Content-Security-Policy',csp);return super().end_headers()
with tempfile.TemporaryDirectory() as tmp:
 folder=Path(tmp)/'profile';folder.mkdir()
 proc=subprocess.Popen([os.getenv('ASTRID_QA_PYTHON',sys.executable),'-c',"from pathlib import Path;import sys;from core.api.desktop import serve;serve(Path(sys.argv[1]))",str(folder)],cwd=core,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf8')
 lock=threading.Lock()
 def call(q):
  with lock:
   proc.stdin.write(json.dumps(q,ensure_ascii=False)+'\n');proc.stdin.flush();s=proc.stdout.readline()
   if not s:raise RuntimeError('core died '+proc.stderr.read())
   return json.loads(s)
 def rpc(action,**q):return call({'op':'runtime','action':action,'requestId':str(uuid4()),**q})
 def save(kind,title,body='',meta=None,**kw):return rpc('entity.save',entity=dict(kind=kind,title=title,body=body,meta=meta or {},**kw))['entity']
 def list_(kind):return rpc('entity.list',kind=kind,limit=100)['items']
 def subject(sid):return rpc('entity.get',id=sid)['entity']
 def track(r):return rpc('study.auto.list')['items']
 def preview(i):return rpc('study.auto.preview',targetId=i)
 def wait(check,timeout=12):
  deadline=time.monotonic()+timeout
  while time.monotonic()<deadline:
   x=check()
   if x:return x
   p.wait_for_timeout(150)
  raise AssertionError('Expected core result not reached')
 def pdf_bytes():
  # Minimal real vector PDF generated with reportlab, two extractable pages.
  from reportlab.pdfgen.canvas import Canvas
  b=io.BytesIO();c=Canvas(b,pagesize=(595,842));c.drawString(60,700,'Biochemistry - lecture introduction.');c.showPage();c.drawString(60,700,'Biochemistry: kinase has catalytic activity. Question: what is a kinase?');c.drawString(60,680,'Kinase is an enzyme. Cell is a unit. Nucleus is a structure.');c.showPage();c.save();return b.getvalue()
 def put_pdf(raw):
  ref='doc:study-auto-fixture:'+hashlib.sha256(raw).hexdigest();digest=hashlib.sha256(raw).hexdigest()
  for i in range(0,len(raw),768*1024):assert call(dict(op='asset',action='put',ref=ref,digest=digest,size=len(raw),mime='application/pdf',part=i//(768*1024),data=base64.b64encode(raw[i:i+768*1024]).decode())) is True
  assert call(dict(op='asset',action='finish',ref=ref,digest=digest)) is True
  return ref,digest
 s=save('Subject','Biochemistry');sid=s['id'];t=save('Topic','Enzymes',meta={'subjectId':sid})
 private=save('File','Closed fixture','secret phrase',{},private=True)
 data=pdf_bytes();ref,digest=put_pdf(data);material=save('File','Clinical-study-fixture.pdf','',{'assetRef':ref,'sha256':digest,'mime':'application/pdf','size':len(data)})
 # Synthetic 6-minute WAV with two timestamped transcript excerpts.
 audio=io.BytesIO()
 with wave.open(audio,'wb') as w:w.setparams((1,2,8000,0,'NONE','not compressed'));w.writeframes(b'\0\0'*(8000*310))
 vtt=b'WEBVTT\n\n00:00:01.000 --> 00:00:02.500\n'+ 'Определение: ткань состоит из клеток. Важно запомните.'.encode()+b'\n\n00:05:01.000 --> 00:05:05.000\n'+'Домашнее задание: подготовить доклад. Консультация. Страница 17.'.encode()+b'\n'
 server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=str(here/'dist')));threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   br=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/tmp/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=br.new_context(viewport={'width':1440,'height':1000},locale='ru-RU',accept_downloads=True)
   p=ctx.new_page();p.set_default_timeout(25000);errors=[];external=[];p.on('pageerror',lambda e:errors.append(str(e)))
   address='http://127.0.0.1:'+str(server.server_port)
   p.route('**/*',lambda r:r.continue_() if r.request.url.startswith((address+'/','data:','blob:')) else (external.append(r.request.url),r.abort()))
   p.expose_binding('__astridInvoke',lambda source,cmd,args:call(args['request']) if source['frame']==p.main_frame else {'error':'not_parent'})
   p.add_init_script("if(window===window.top)window.__TAURI_INTERNALS__={invoke:(c,a)=>window.__astridInvoke(c,a)}")
   p.goto(address,wait_until='networkidle');p.get_by_role('button',name='Полевой журнал',exact=True).click();f=p.locator('astrid-field')
   def get(n,scope=None):return (scope if scope is not None else f).get_by_role('button',name=n,exact=True)
   def approve(n,scope=None):p.once('dialog',lambda a:a.accept());get(n,scope).click()
   def summary(n,scope=None):return (scope if scope is not None else f).get_by_text(n,exact=True)
   def shot(n):p.screenshot(path=str(out/(n+'.png')))
   def select_subject(area=None):
    target=(area if area is not None else f).get_by_label('Дисциплина результата',exact=True)
    target.select_option(sid)
    opt=(area if area is not None else f).get_by_label('Тема результата',exact=True)
    opt.locator('option[value="'+t['id']+'"]').wait_for(state='attached');opt.select_option(t['id'])
   def track_area():return f.locator('.study-auto-review').first
   print('Record import',flush=True)
   p.get_by_label('Импорт аудио',exact=True).set_input_files({'name':'QA-stage9-lecture.wav','mimeType':'audio/wav','buffer':audio.getvalue()})
   get('История').click();f.get_by_role('button',name='QA-stage9-lecture.wav',exact=False).first.click()
   p.get_by_label('Импорт расшифровки VTT / JSON',exact=True).set_input_files({'name':'transcript.vtt','mimeType':'text/vtt','buffer':vtt})
   f.get_by_text('Домашнее задание: подготовить доклад',exact=False).first.wait_for()
   get('Синхронизировать оригинал и фрагменты').click();f.get_by_text('Проверен оригинал',exact=False).wait_for(timeout=40000)
   rec=wait(lambda:next((r for r in list_('Recording') if 'QA-stage9-lecture' in r['title']),None));rid=rec['id']
   summary('Автоматический черновик лекции').click()
   area=track_area();get('Включить автоматический разбор',area).wait_for()
   assert not track(None)
   approve('Включить автоматический разбор',area);area.get_by_text('2 проверяемых выписок',exact=False).wait_for()
   d=preview(rid);assert d['total']==2 and d['items'][1]['citation']['location']['timeMs']==301000 and d['items'][1]['mentionedPages']==[17]
   assert d['providerUsed'] is False
   a,b=[r['refId'] for r in d['items']]
   assert not [n for n in list_('Note') if n['meta'].get('autoDraftDigest')]
   area.get_by_text('Блок с 05:00',exact=False).first.wait_for();shot('01-lecture-exact-timeline')
   card=area.locator('article').filter(has_text='Домашнее задание').first
   get('Перейти к оригинальному аудио',card).click();assert abs(f.locator('audio').evaluate('(e)=>e.currentTime')-301)<1.5
   select_subject(area)
   card.get_by_text('Создать задачу из цитаты',exact=True).click();p.get_by_label('Название задачи '+b[:8]).fill('Доклад QA');p.get_by_label('Явный срок задачи '+b[:8]).fill('2027-01-20');approve('Подтвердить учебную задачу',card)
   task=wait(lambda:next((n for n in list_('Task') if n['title']=='Доклад QA'),None));assert task['meta']['date']=='2027-01-20' and task['meta']['subjectId']==sid
   area.get_by_text('Подтвердить событие календаря',exact=True).wait_for();select_subject(area)
   card=area.locator('article').filter(has_text='Домашнее задание').first;card.get_by_text('Подтвердить событие календаря',exact=True).click();p.get_by_label('Название события '+b[:8]).fill('Консультация QA');p.get_by_label('Начало события '+b[:8]).fill('2027-01-19T10:00');p.get_by_label('Конец события '+b[:8]).fill('2027-01-19T11:00');approve('Внести проверенное событие в календарь',card)
   event=wait(lambda:next((n for n in list_('Note') if n['title']=='Консультация QA'),None));assert event['meta']['calendarOccurrenceId'];cal=call({'op':'calendar','action':'range','start':'2027-01-19','end':'2027-01-20','timezone':'Europe/Moscow'});assert any(e['id']==event['meta']['calendarOccurrenceId'] for e in cal['events'])
   area.get_by_label('Название итогового конспекта',exact=True).wait_for();select_subject(area);area.get_by_label('Название итогового конспекта',exact=True).fill('Лекция QA · проверенные выписки')
   area.get_by_label('Включить выписку '+a[:8]).check();area.get_by_label('Включить выписку '+b[:8]).check();approve('Сохранить выбранные выписки как конспект',area)
   note=wait(lambda:next((n for n in list_('Note') if n['title']=='Лекция QA · проверенные выписки'),None));assert len(note['meta']['citations'])==2 and rpc('source.verify',citations=note['meta']['citations'])['allVerified']
   get('Органайзер').click();summary('Учебные задачи и события · на проверку').click();f.get_by_text('QA-stage9-lecture',exact=False).first.wait_for();shot('02-organizer-review')
   print('Material classification',flush=True)
   get('Учёба').click();p.get_by_label('Дисциплина тетради',exact=True).select_option(sid);summary('Учебные черновики и классификация').click()
   p.get_by_label('Источник для автоматического разбора',exact=True).select_option(material['id']);get('Настроить выбранный источник').click()
   area=track_area();get('Включить автоматический разбор',area).wait_for();area.get_by_label('Сравнить дисциплину Biochemistry').check();approve('Включить автоматический разбор',area)
   area.get_by_text('2 проверяемых выписок',exact=False).wait_for();d=preview(material['id']);assert d['classification'][0]['subjectId']==sid
   page2=next(r for r in d['items'] if r['citation']['location'].get('page')==2);ref2=page2['refId']
   assert 'kinase' in page2['citation']['quote'];shot('03-pdf-classification')
   select_subject(area);area.get_by_label('Включить выписку '+ref2[:8]).check();area.get_by_text('Классификация материала',exact=True).click();area.get_by_label('Название классифицированного материала').fill('Biochemistry QA.pdf');area.get_by_label('Теги результата').fill('kinase, enzyme');approve('Принять классификацию выбранной выписки',area)
   classified=wait(lambda:(e if (e:=subject(material['id']))['revision']>material['revision'] else None));assert classified['meta']['subjectId']==sid and classified['meta']['topicId']==t['id']
   # The UI opened a fresh verified snapshot with true page coordinates.
   area.locator('article').filter(has_text='kinase').first.wait_for();page=area.locator('article').filter(has_text='kinase').first
   get('Открыть проверенную страницу',page).click();expect(p.get_by_label('Номер страницы',exact=True)).to_have_value('2',timeout=40000);expect(p.get_by_label('Текст страницы',exact=True)).to_have_value(__import__('re').compile('.*kinase.*'),timeout=40000);expect(p.get_by_label('Номер страницы',exact=True)).to_be_enabled();(out/'04-real-pdf-page.png').write_bytes(base64.b64decode(f.get_by_label('Изображение страницы PDF').evaluate("e=>e.toDataURL('image/png').split(',')[1]")));assert f.get_by_label('Изображение страницы PDF').evaluate("e=>{let b=e.getContext('2d').getImageData(0,0,e.width,e.height).data;let n=0;for(let i=0;i<b.length;i+=4)if(b[i]<100&&b[i+1]<100&&b[i+2]<100)n++;return n>100}")
   print('Verified training',flush=True)
   get('Учёба').click();expect(get('Учёба')).to_have_attribute('aria-current','page');sel=p.get_by_label('Дисциплина тетради',exact=True);sel.wait_for()
   if sel.input_value()!=sid:sel.select_option(sid)
   try:summary('Упражнения с точным проверяемым эталоном').click()
   except Exception:
    print('STUDY DOM',f.evaluate("(e)=>e.shadowRoot.textContent").strip()[-5000:],flush=True);shot('debug-study-practice');raise
   p.get_by_label('Источник проверяемого упражнения',exact=True).select_option(classified['id']);p.get_by_label('Фраза для цитаты упражнения').fill('kinase');get('Найти точную цитату упражнения').click();f.get_by_role('button',name='Использовать цитату',exact=False).first.click()
   p.get_by_label('Название упражнения с цитатой').fill('Что такое kinase?');p.get_by_label('Формат проверяемого упражнения').select_option('choice');p.get_by_label('Проверяемые варианты выбора').fill('Kinase is an enzyme\nNot a verified answer');p.get_by_label('Верный вариант с цитатой').fill('1');approve('Сохранить упражнение с доказательством');f.get_by_text('Упражнение сохранено с проверенным источником',exact=True).wait_for()
   try:question=wait(lambda:next((q for q in list_('Question') if q['title']=='Что такое kinase?'),None))
   except Exception:
    print('ASSESSMENT STATUS',f.locator('#field-status').inner_text(),flush=True);print('CITATIONS',rpc('source.extract',sourceIds=[classified['id']],query='kinase')['items'],flush=True);shot('debug-assessment');raise
   assert question['meta']['assessment']['mode']=='choice'
   summary('Упражнения с точным проверяемым эталоном').click();p.get_by_label('Сохранённое проверяемое упражнение').select_option(question['id']);get('Начать точное упражнение').click();p.get_by_label('Мой проверяемый выбор').select_option('0');get('Проверить буквальный ответ').click();f.get_by_text('Совпадает с эталоном',exact=False).wait_for();shot('05-objective-practice');approve('Зафиксировать локальный результат упражнения')
   review=wait(lambda:next((q for q in list_('Review') if q['meta'].get('questionId')==question['id']),None));assert review['meta']['officialGrade'] is False and review['meta']['sourceVerified'] is True
   # Privacy change invalidates both the exact draft and derived practice.
   rpc('entity.save',entity={**classified,'private':True})
   assert not any(x['targetId']==classified['id'] for x in track(None))
   assert subject(question['id'])['private'] and subject(review['id'])['private']
   q=call(dict(op='assessment',action='evaluate',questionId=question['id'],revision=question['revision'],answer='0'));assert q.get('error')
   assert not errors and not external,(errors,external)
   print('PASS actual Study/Record/Organizer: local audio+VTT, source timecodes, reviewed task/event/note, real PDF page, material classification, objective choice and privacy seal; zero page errors/external requests',flush=True)
   br.close()
 finally:
  proc.stdin.close();proc.wait(timeout=20);server.shutdown()
