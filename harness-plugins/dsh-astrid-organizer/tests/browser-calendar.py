"""Actual organizer bundle registration + local bridge over a loopback fixture server.
The DSH slot host is simulated, but every calendar RPC uses the real SQLite bridge.
No account, API key, personal database or remote service is used.
"""
from pathlib import Path
import tempfile,subprocess,threading,os,json,sys,contextlib
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright,expect
TESTS=Path(__file__).resolve().parent
PROJECT=TESTS.parents[2]/'astrid'
ROOT=Path(tempfile.mkdtemp(prefix='astrid-calendar-browser-'))
subprocess.run(['node',str(TESTS/'build-calendar-fixture.cjs'),str(ROOT)],check=True)
env={**os.environ,'ASTRID_DATA_DIR':tempfile.mkdtemp(prefix='astrid-cal-ui-'),'PYTHONDONTWRITEBYTECODE':'1'}
subprocess.run([sys.executable,'-c',"import os;from pathlib import Path;from core.adapters.storage import profile;from core.application.calendar import apply,snapshot;\nwith profile(Path(os.environ['ASTRID_DATA_DIR'])) as db: apply(db,snapshot(Path('tests/fixtures/first.csv')))"],cwd=PROJECT,env=env,check=True)
process=subprocess.Popen([sys.executable,'-m','core.api.bridge','--serve'],cwd=PROJECT,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8')
lock=threading.Lock();calls=[]
def rpc(q):
 with lock:
  process.stdin.write(json.dumps(q)+'\n');process.stdin.flush()
  data=process.stdout.readline()
  if not data:raise RuntimeError('bridge failed: '+process.stderr.read())
  result=json.loads(data)
  calls.append((q.get('action',q.get('op')),result.get('ok')))
  return result
class HTTP(SimpleHTTPRequestHandler):
 def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(ROOT),**kwargs)
 def do_POST(self):
  if self.path!='/api/astrid-local/v1' or self.headers.get('X-Astrid-Local')!='1':
   self.send_error(403);return
  q=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
  result=rpc(q);data=json.dumps(result).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
 def log_message(self,*a):pass
server=ThreadingHTTPServer(('127.0.0.1',0),HTTP)
threading.Thread(target=server.serve_forever,daemon=True).start()
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=os.environ.get('ASTRID_CHROMIUM'),args=['--no-sandbox','--disable-dev-shm-usage','--no-proxy-server'])
  ctx=b.new_context(viewport={'width':1400,'height':1000},timezone_id='Europe/Moscow',locale='ru-RU')
  page=ctx.new_page();errors=[]
  page.on('pageerror',lambda e: errors.append(str(e)))
  page.on('dialog',lambda d:d.accept())
  page.add_init_script("if(!localStorage.getItem('astrid.calendar.date'))localStorage.setItem('astrid.calendar.date','2027-02-01');localStorage.setItem('astrid.calendar.tz','Europe/Moscow')")
  page.goto(f'http://127.0.0.1:{server.server_port}/')
  page.get_by_role('button',name='Календарь',exact=True).click()
  expect(page.locator('.cx-status')).to_have_count(0)
  expect(page.locator('.cx-day.selected .cx-day-number')).to_have_text('1')
  expect(page.locator('.cx-agenda-row')).to_have_count(2)
  # Clicking imported schedule entry cannot accidentally modify it.
  page.locator('.cx-agenda-row .cx-agenda-record').first.click()
  expect(page.locator('.cx-modal')).to_be_visible()
  expect(page.locator('.cx-modal')).to_contain_text('Только для просмотра')
  expect(page.locator('.cx-modal').get_by_role('button',name='Сохранить')).to_have_count(0)
  page.locator('.cx-modal').get_by_role('button',name='Закрыть',exact=True).click()
  # Main organizer's existing create button opens calendar form.
  page.get_by_role('button',name='＋  Создать',exact=True).click()
  modal=page.locator('.cx-modal')
  expect(modal).to_be_visible()
  modal.get_by_label('Название',exact=True).fill('Разбор конспекта')
  modal.get_by_label('Начало',exact=True).fill('2027-02-01T10:30')
  modal.get_by_label('Конец',exact=True).fill('2027-02-01T11:30')
  modal.get_by_label('Место',exact=True).fill('Учебная аудитория')
  modal.get_by_role('button',name='Сохранить',exact=True).click()
  expect(modal).not_to_be_visible()
  expect(page.locator('.cx-aside')).to_contain_text('Разбор конспекта')
  # all-day event with exclusive final day.
  page.get_by_role('button',name='+ Событие',exact=True).click()
  modal.get_by_label('Название',exact=True).fill('Учебный проект')
  modal.get_by_label('Весь день').check()
  modal.get_by_label('Начало',exact=True).fill('2027-02-01')
  modal.get_by_label('Конец (не включая)',exact=True).fill('2027-02-03')
  modal.get_by_role('button',name='Сохранить',exact=True).click()
  expect(modal).not_to_be_visible()
  expect(page.locator('.cx-aside')).to_contain_text('Учебный проект')
  # Task uses actual Organizer stream and revision-aware update.
  page.get_by_role('button',name='+ Задача',exact=True).click()
  modal.get_by_label('Название',exact=True).fill('Подготовить словарь')
  modal.get_by_label('Время',exact=True).fill('14:00')
  modal.get_by_role('button',name='Сохранить',exact=True).click()
  expect(modal).not_to_be_visible()
  expect(page.locator('.cx-aside')).to_contain_text('Подготовить словарь')
  stream=rpc({'op':'read','names':['organizer']})
  assert stream['ok'] and any(x['text']=='Подготовить словарь' for x in stream['value']['organizer']['data']),stream
  page.get_by_role('button',name='Завершить: Подготовить словарь',exact=True).click()
  expect(page.get_by_role('button',name='Вернуть: Подготовить словарь',exact=True)).to_be_visible()
  # Week and day render real colliding lecture + newly created entry in separate lanes.
  page.get_by_role('button',name='Неделя',exact=True).click()
  expect(page.locator('.cx-hourcol')).to_have_count(7)
  expect(page.locator('.cx-event-block').filter(has_text='Разбор конспекта')).to_have_count(1)
  box=page.locator('.cx-event-block').filter(has_text='Разбор конспекта').evaluate('(e)=>({l:e.style.left,w:e.style.width})')
  assert '50%' in box['w'],box
  page.locator('.cx-scroll').evaluate('(e)=>{e.scrollTop=7*56}')
  page.mouse.move(1390,990);page.wait_for_timeout(250);page.screenshot(path=str(ROOT/'week.png'))
  page.get_by_role('button',name='День',exact=True).click()
  expect(page.locator('.cx-hourcol')).to_have_count(1)
  # Update via selected day agenda. Confirm persistence after a browser reload.
  page.locator('.cx-agenda-record').filter(has_text='Разбор конспекта').click()
  modal.get_by_label('Название',exact=True).fill('Разбор конспекта · готово')
  modal.get_by_role('button',name='Сохранить').click()
  expect(page.locator('.cx-aside')).to_contain_text('Разбор конспекта · готово')
  page.reload();page.get_by_role('button',name='Календарь',exact=True).click()
  expect(page.locator('.cx-aside')).to_contain_text('Разбор конспекта · готово')
  # Day selector: all-day interval excludes Feb 3.
  datefield=page.get_by_role('textbox',name='Перейти к дате')
  datefield=page.get_by_label('Перейти к дате')
  datefield.fill('2027-02-03')
  expect(page.locator('.cx-aside')).not_to_contain_text('Учебный проект')
  datefield.fill('2027-02-01')
  expect(page.locator('.cx-aside')).to_contain_text('Учебный проект')
  # Month view and protected data retain correctly; screenshot test fixture.
  page.get_by_role('button',name='Месяц',exact=True).click()
  expect(page.locator('.cx-day')).to_have_count(28)
  page.mouse.move(1390,990);page.wait_for_timeout(250);page.screenshot(path=str(ROOT/'month.png'))
  page.set_viewport_size({'width':390,'height':844})
  page.mouse.move(380,840);page.wait_for_timeout(250);page.screenshot(path=str(ROOT/'mobile.png'),full_page=False)
  assert page.locator('.calx').evaluate('e=>e.scrollWidth<=e.clientWidth+2')
  page.set_viewport_size({'width':1400,'height':1000})
  # Existing ICS pipeline remains usable with explicit preview/commit, no mutation before confirmation.
  page.get_by_role('button',name='Импорт ICS',exact=True).click()
  modal.get_by_label('Название источника').fill('Тестовый календарь')
  ics='BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//ASTRID QA//RU\r\nBEGIN:VEVENT\r\nUID:browser-ui-ics-01@example.test\r\nDTSTART:20270204T090000Z\r\nDTEND:20270204T100000Z\r\nDTSTAMP:20270101T000000Z\r\nSUMMARY:Импортированный семинар\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n'
  modal.locator('input[type=file]').set_input_files({'name':'test.ics','mimeType':'text/calendar','buffer':ics.encode()})
  modal.get_by_role('button',name='Предпросмотр').click()
  expect(modal.get_by_role('button',name='Подтвердить')).to_be_visible()
  before=rpc({'op':'calendar','action':'range','start':'2027-02-04','end':'2027-02-05','timezone':'Europe/Moscow'})
  assert before['ok'] and not before['value']['events'],before
  modal.get_by_role('button',name='Подтвердить').click()
  expect(modal).not_to_be_visible()
  page.get_by_label('Перейти к дате').fill('2027-02-04')
  expect(page.locator('.cx-aside')).to_contain_text('Импортированный семинар')
  page.get_by_role('button',name='Экспорт ICS',exact=True).click()
  expect(modal.get_by_label('Источник').locator('option').first).to_be_attached()
  modal.get_by_role('button',name='Сохранить ICS').click()
  expect(modal).to_contain_text('Файл:')
  modal.get_by_role('button',name='Закрыть',exact=True).click()
  page.get_by_label('Перейти к дате').fill('2027-02-01')
  expect(page.locator('.cx-aside')).to_contain_text('Разбор конспекта · готово')
  # Revision-aware conflict: another client modifies the same event while editing.
  snapshot=rpc({'op':'calendar','action':'range','start':'2027-02-01','end':'2027-02-02','timezone':'Europe/Moscow'})
  latest=next(x for x in snapshot['value']['events'] if x['title']=='Разбор конспекта · готово')
  page.locator('.cx-agenda-record').filter(has_text='Разбор конспекта · готово').click()
  changed=rpc({'op':'calendar','action':'event_update','id':latest['id'],'revision':latest['revision'],'fields':{'location':'Новая аудитория'}})
  assert changed['ok'],changed
  modal.get_by_role('button',name='Сохранить').click()
  expect(modal.get_by_role('alert')).to_contain_text('Запись была изменена')
  modal.get_by_role('button',name='Отмена',exact=True).click()
  expect(page.locator('.cx-aside')).to_contain_text('Новая аудитория')
  # A repeated DST hour is selectable explicitly instead of silently shifting dates.
  page.get_by_label('Перейти к дате').fill('2027-10-31')
  page.get_by_role('button',name='+ Событие',exact=True).click()
  modal.get_by_label('Название',exact=True).fill('Проверка перехода времени')
  modal.get_by_label('Часовой пояс (IANA)',exact=True).fill('Europe/Berlin')
  modal.get_by_label('Начало',exact=True).fill('2027-10-31T02:40')
  modal.get_by_label('Конец',exact=True).fill('2027-10-31T02:15')
  modal.get_by_label('Начало · повторяющийся час').select_option('+02:00')
  modal.get_by_label('Конец · повторяющийся час').select_option('+01:00')
  modal.get_by_role('button',name='Сохранить').click()
  expect(modal).not_to_be_visible()
  page.get_by_label('Часовой пояс (IANA)',exact=True).fill('Europe/Berlin')
  page.get_by_label('Часовой пояс (IANA)',exact=True).press('Enter')
  expect(page.locator('.cx-aside')).to_contain_text('Проверка перехода времени')
  expect(page.locator('.cx-aside')).to_contain_text('Переход часового пояса')
  page.get_by_label('Часовой пояс (IANA)',exact=True).fill('Europe/Moscow')
  page.get_by_label('Часовой пояс (IANA)',exact=True).press('Enter')
  page.get_by_label('Перейти к дате').fill('2027-02-01')
  expect(page.locator('.cx-aside')).to_contain_text('Разбор конспекта · готово')
  # Existing organizer search is calendar-aware; no fallback to obsolete localStorage event lists.
  page.get_by_role('button',name='⌕  Поиск').click()
  page.get_by_role('searchbox').fill('словарь')
  expect(page.locator('.cx-aside')).to_contain_text('Подготовить словарь')
  expect(page.locator('.cx-aside')).not_to_contain_text('Разбор конспекта · готово')
  page.get_by_role('button',name='Закрыть',exact=True).click()
  expect(page.locator('.cx-aside')).to_contain_text('Разбор конспекта · готово')
  # Delete event, task and verify no duplicate store: inspect the same actual bridge.
  page.locator('.cx-agenda-record').filter(has_text='Разбор конспекта · готово').click()
  modal.get_by_role('button',name='Удалить',exact=True).click()
  expect(page.locator('.cx-aside')).not_to_contain_text('Разбор конспекта · готово')
  page.locator('.cx-agenda-record').filter(has_text='Подготовить словарь').click()
  modal.get_by_role('button',name='Удалить',exact=True).click()
  expect(page.locator('.cx-aside')).not_to_contain_text('Подготовить словарь')
  result=rpc({'op':'calendar','action':'range','start':'2027-02-01','end':'2027-02-04','timezone':'Europe/Moscow'})
  assert result['ok'] and len(result['value']['events'])==3 and not result['value']['tasks'],result
  assert not errors,errors
  print('Preview directory:',ROOT)
  print('PASS: actual organizer bundle + bridge + SQLite: protected imported entries, create timed/all-day event and task, mark done, overlap lanes, week/day/month, update, reload, exclusive end, delete, compact 390px, shared organizer stream, ICS preview/commit/export, revision conflict, DST repeated hours. '+str(len(calls))+' real RPC calls. No browser JS errors.')
  b.close()
finally:
 server.shutdown();process.terminate();process.wait(timeout=10)
