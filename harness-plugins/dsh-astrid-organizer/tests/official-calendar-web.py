"""End-to-end calendar in the actual official DSH web shell and real SQLite.
Uses a disposable DSH_HOME, no API credentials or personal profile.
Set ASTRID_DSH_BIN, ASTRID_TEST_PYTHON (venv with requirements.lock), and optionally ASTRID_CHROMIUM/ASTRID_QA_OUT.
"""
from pathlib import Path
import tempfile,subprocess,os,signal,re,select,json,time
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[3];OUT=Path(os.environ.get('ASTRID_QA_OUT',tempfile.mkdtemp(prefix='astrid-official-calendar-')));OUT.mkdir(parents=True,exist_ok=True)
import sys
dsh=os.environ.get('ASTRID_DSH_BIN','dsh');python=os.environ.get('ASTRID_TEST_PYTHON',sys.executable)
with tempfile.TemporaryDirectory(prefix='astrid-real-calendar-web-') as td:
 tmp=Path(td);packs=tmp/'packs';packs.mkdir()
 env={**os.environ,'DSH_HOME':str(tmp/'dsh'),'ASTRID_ROOT':str(ROOT/'astrid'),'ASTRID_PYTHON':python,'ASTRID_DATA_DIR':str(tmp/'data'),'NO_PROXY':'localhost,127.0.0.1'}
 def rpc(action,**fields):
  p=subprocess.run([python,'-m','core.api.bridge'],cwd=ROOT/'astrid',env=env,input=json.dumps({'op':'calendar','action':action,**fields}),capture_output=True,text=True,check=True)
  result=json.loads(p.stdout);assert result['ok'],result;return result['value']
 # Explicit synthetic records persisted to actual SQLite before the browser opens.
 for day,title,start,end in [(14,'Демо: гистология','08:30','10:00'),(14,'Демо: химия','10:15','11:30'),(16,'Демо: конспект','12:00','13:00'),(20,'Демо: семинар','09:00','10:30')]:
  date='2027-01-'+str(day);rpc('event_create',fields={'title':title,'start':date+'T'+start,'end':date+'T'+end,'allDay':False,'timezone':'Europe/Moscow','location':'Тестовая аудитория'})
 rpc('task_create',fields={'title':'Демо: повторение','date':'2027-01-14','time':'13:00','minutes':25,'done':False})
 for name in ['dsh-astrid','dsh-astrid-memory','dsh-astrid-organizer']:
  subprocess.run(['npm','pack','--silent','--pack-destination',str(packs)],cwd=ROOT/'harness-plugins'/name,env=env,check=True)
 subprocess.run([dsh,'--profile','smoke','--from-default-profile','web','--dump-config'],stdout=subprocess.DEVNULL,check=True,env=env)
 subprocess.run([dsh,'plugin','--profile','smoke','add',*map(str,packs.glob('*.tgz'))],check=True,env=env)
 log=tmp/'server.log'
 with log.open('wb') as stream:
  server=subprocess.Popen([dsh,'--profile','smoke','--no-open','--host','127.0.0.1','--port','0'],env=env,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
 try:
  url=None
  for _ in range(75):
   text=log.read_text(errors='replace');match=re.search(r'dsh web: (http://[^\s]+)',text)
   if match:url=match[1];break
   if server.poll() is not None:break
   time.sleep(.25)
  if not url:print(log.read_text(errors='replace')[-1600:])
  assert url,'Harness web server did not start'
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('ASTRID_CHROMIUM'),args=['--no-sandbox','--disable-dev-shm-usage','--no-proxy-server'])
   page=browser.new_page(viewport={'width':1440,'height':1000},locale='ru-RU',timezone_id='Europe/Moscow',reduced_motion='reduce',color_scheme='dark')
   errors=[];page.on('pageerror',lambda e:errors.append(str(e)));responses=[]
   page.on('response',lambda r:responses.append((r.status,r.url.split('?')[0])) if '/api/astrid-local/v1' in r.url else None)
   page.goto(url,wait_until='domcontentloaded');page.wait_for_timeout(1600)
   for i in range(8):
    for pattern in (re.compile('Continue|Продолжить',re.I),re.compile('^Close$|^Закрыть$',re.I)):
     candidates=page.get_by_role('button',name=pattern)
     for candidate in reversed(candidates.all()):
      if candidate.is_visible():
       try:candidate.click(timeout=1200)
       except Exception:pass
       break
    page.wait_for_timeout(850)
   page.screenshot(path=str(OUT/'official-dsh-start.png'))
   print('Shell visible',page.locator('body').inner_text()[:250])
   rail=page.locator('.astrid-sdk-rail');rail.wait_for(timeout=15000)
   btn=rail.get_by_role('button',name='Календарь',exact=True)
   if not btn.count():btn=rail.get_by_role('button',name='Органайзер',exact=True)
   btn.click()
   if not page.locator('.calx').count():page.locator('[data-astrid-page="organizer"]').get_by_role('button',name='Календарь',exact=True).click()
   page.locator('.calx').wait_for()
   page.get_by_label('Перейти к дате').fill('2027-01-14')
   expect(page.locator('.cx-aside')).to_contain_text('Демо: гистология',timeout=20000)
   expect(page.locator('.cx-aside')).to_contain_text('Демо: повторение')
   page.get_by_role('heading',name='Календарь',exact=True).click();page.mouse.move(1430,990);page.wait_for_timeout(200)
   page.screenshot(path=str(OUT/'official-dsh-calendar.png'))
   page.get_by_role('button',name='+ Событие',exact=True).click()
   modal=page.locator('.cx-modal');expect(modal).to_be_visible()
   modal.get_by_label('Название',exact=True).fill('Реальный Harness QA')
   modal.get_by_role('button',name='Сохранить',exact=True).click();expect(modal).not_to_be_visible()
   expect(page.locator('.cx-aside')).to_contain_text('Реальный Harness QA')
   page.get_by_role('button',name='Завершить: Демо: повторение',exact=True).click()
   expect(page.get_by_role('button',name='Вернуть: Демо: повторение',exact=True)).to_be_visible()
   data=rpc('range',start='2027-01-14',end='2027-01-15',timezone='Europe/Moscow')
   assert any(e['title']=='Реальный Harness QA' for e in data['events'])
   assert next(t for t in data['tasks'] if t['title']=='Демо: повторение')['done']
   page.locator('.cx-agenda-record').filter(has_text='Реальный Harness QA').click()
   page.on('dialog',lambda a:a.accept());modal.get_by_role('button',name='Удалить',exact=True).click()
   expect(page.locator('.cx-aside')).not_to_contain_text('Реальный Harness QA')
   assert not any(e['title']=='Реальный Harness QA' for e in rpc('range',start='2027-01-14',end='2027-01-15',timezone='Europe/Moscow')['events'])
   assert any(status==200 for status,_ in responses),responses
   print('Output:',OUT)
   print('PASS: official DSH web shell + installed FRID rail + organizer + actual same-origin host route + Python SQLite; created event, completed task, deleted event; successful HTTP responses',len(responses),'JS errors',errors)
   assert not errors,errors
   browser.close()
 finally:
  os.killpg(server.pid,signal.SIGTERM)
