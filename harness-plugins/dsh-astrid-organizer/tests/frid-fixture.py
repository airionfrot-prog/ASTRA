from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
import os,json,threading,uuid,datetime,subprocess,tempfile,socket
from playwright.sync_api import sync_playwright,expect
TESTS=Path(__file__).resolve().parent
ROOT=Path(tempfile.mkdtemp(prefix='astrid-frid-calendar-'))
subprocess.run(['node',str(TESTS/'build-frid-fixture.cjs'),str(ROOT)],check=True)
with socket.socket() as sock:
 sock.bind(('127.0.0.1',0));cdp_port=sock.getsockname()[1]
# Explicitly synthetic fixture. These entries are not a user's calendar or a database.
base=[]
for d,name,time,minutes,source in [(5,'Демо: Материалы','10:00',60,'manual'),(7,'Демо: Семинар','10:00',90,'feed'),(9,'Демо: Подготовка','12:00',60,'manual'),(14,'Демо: Гистология','08:30',90,'feed'),(14,'Демо: Химия','10:15',60,'manual'),(16,'Демо: Конспект','12:00',30,'manual'),(20,'Демо: Лекция','09:00',90,'feed'),(23,'Демо: Материалы','10:00',45,'manual'),(26,'Демо: Повторение','14:00',45,'manual'),(28,'Демо: Практикум','09:00',90,'feed')]:
    day=f'2027-01-{d:02}';a=day+'T'+time;b=(datetime.datetime.fromisoformat(a)+datetime.timedelta(minutes=minutes)).isoformat()[:16]
    base.append({'id':str(uuid.uuid4()),'revision':1,'title':name,'start':a,'end':b,'startUtc':(datetime.datetime.fromisoformat(a)-datetime.timedelta(hours=3)).isoformat()+'+00:00','endUtc':(datetime.datetime.fromisoformat(b)-datetime.timedelta(hours=3)).isoformat()+'+00:00','timezone':'Europe/Moscow','eventTimezone':'Europe/Moscow','originalStart':a+'+03:00','originalEnd':b+'+03:00','allDay':False,'source':source,'editable':source=='manual','location':'Тестовая аудитория','description':'Тестовая запись'})
events=base.copy();tasks=[{'id':'qa-task-1','revision':1,'title':'Демо: Повторение','date':'2027-01-14','time':'13:00','minutes':25,'done':False},{'id':'qa-task-2','revision':1,'title':'Демо: Конспект','date':'2027-01-14','time':'16:30','minutes':45,'done':False}]
calls=[]
def dispatch(q):
    action=q.get('action');calls.append(action)
    if action=='range':
        first,end=q['start'],q['end'];return {'events':[v.copy() for v in events if v['start'][:10]<end and v['end'][:10]>=first],'tasks':[v.copy() for v in tasks if first<=v['date']<end],'timezone':q['timezone'],'start':first,'end':end}
    if action=='calendar_sources': return {'sources':[]}
    if action not in ('event_create','event_update','event_delete','task_create','task_update','task_delete'): return {'error':'unsupported fixture request'}
    kind,op=action.split('_');rows=events if kind=='event' else tasks
    f=q.get('fields',{}).copy()
    if op=='create':
        if kind=='event':
            f.update({'editable':True,'source':'manual','eventTimezone':f['timezone'],'originalStart':f['start'],'originalEnd':f['end']})
            if not f['allDay']:f['start']=f['start'][:16];f['end']=f['end'][:16]
        f.update(id=q.get('request_id') or str(uuid.uuid4()),revision=1);rows.append(f);return {'id':f['id'],'revision':1,kind:f}
    obj=next((x for x in rows if x['id']==q['id']),None)
    if not obj:return {'error':'not_found'}
    if obj.get('editable') is False:return {'error':'protected'}
    if obj['revision']!=q['revision']:return {'error':'conflict'}
    if op=='delete':rows.remove(obj);return {'id':q['id'],'revision':obj['revision']+1,'deleted':True}
    obj.update(f);obj['revision']+=1;return {'id':q['id'],'revision':obj['revision'],kind:obj}
class HTTP(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw):super().__init__(*a,directory=str(ROOT),**kw)
    def do_POST(self):
        if self.path!='/api/astrid-local/v1' or self.headers.get('X-Astrid-Local')!='1':self.send_error(403);return
        r=dispatch(json.loads(self.rfile.read(int(self.headers['Content-Length']))));data=json.dumps({'ok':not r.get('error'),'value':r,**({'error':r['error']} if r.get('error') else {})}).encode()
        self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def log_message(self,*a):pass
server=ThreadingHTTPServer(('127.0.0.1',0),HTTP);threading.Thread(target=server.serve_forever,daemon=True).start()
try:
 with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.environ.get('ASTRID_CHROMIUM'),args=['--no-sandbox','--disable-dev-shm-usage','--no-proxy-server'])
    c=b.new_context(viewport={'width':1400,'height':1000},timezone_id='Europe/Moscow',locale='ru-RU',reduced_motion='reduce')
    p=c.new_page();err=[];p.on('pageerror',lambda e:err.append(str(e)))
    p.expose_binding('__qaInvoke',lambda source,cmd,args:dispatch(args['request']))
    p.add_init_script("window.__TAURI_INTERNALS__={invoke:(cmd,args)=>window.__qaInvoke(cmd,args)}")
    p.goto(f'http://127.0.0.1:{server.server_port}/native.html');p.evaluate("document.title='FRID Native Calendar Preview'");p.on('dialog',lambda a:a.accept())
    expect(p.get_by_text('Демо: Гистология',exact=True)).to_be_visible()
    p.evaluate("let d=document.createElement('div');d.textContent='ТЕСТОВЫЙ ПРОФИЛЬ · IPC FIXTURE';d.style='position:fixed;right:12px;bottom:12px;font:11px monospace;color:#aaa;z-index:10';document.body.append(d)");p.mouse.move(1390,990);p.screenshot(path=str(ROOT/'FRID-native-calendar.png'))
    # Native card is clickable via agenda, imported detail route is retained.
    p.locator('.calAgendaRow .calEvent').filter(has_text='Демо: Гистология').click()
    assert p.evaluate("window.lessonOpen?.date")== '2027-01-14'
    p.get_by_role('button',name='＋ Событие',exact=True).click()
    modal=p.locator('.astridCalDialog');expect(modal).to_be_visible();modal.get_by_label('Название').fill('UI QA native')
    modal.get_by_role('button',name='Сохранить',exact=True).click();expect(modal).to_have_count(0);expect(p.get_by_text('UI QA native',exact=True)).to_be_visible()
    p.get_by_role('button',name='Неделя',exact=True).click();expect(p.locator('.calWeekDay')).to_have_count(7)
    p.get_by_role('button',name='День',exact=True).click();expect(p.locator('.calDay')).to_be_visible()
    p.get_by_role('button',name='＋ Задача',exact=True).click();expect(modal).to_be_visible();modal.get_by_label('Название').fill('UI QA native task');modal.get_by_label('Длительность, мин').fill('25');modal.get_by_role('button',name='Сохранить',exact=True).click();expect(modal).to_have_count(0)
    p.get_by_role('checkbox',name='Выполнить UI QA native task',exact=True).click();expect(p.get_by_role('checkbox',name='Возобновить UI QA native task',exact=True)).to_be_checked()
    p.get_by_text('UI QA native task',exact=True).click();modal.get_by_label('Название').fill('UI QA edited task');modal.get_by_role('button',name='Сохранить',exact=True).click();expect(modal).to_have_count(0)
    p.get_by_label('Поиск по календарю').fill('edited');expect(p.get_by_text('UI QA edited task',exact=True)).to_be_visible();expect(p.get_by_text('UI QA native',exact=True)).to_have_count(0);p.get_by_label('Поиск по календарю').fill('')
    p.locator('.calOptions summary').click();p.get_by_label('Часовой пояс календаря').fill('UTC');p.get_by_role('button',name='Применить',exact=True).click();expect(p.locator('.calTop')).to_contain_text('UTC')
    p.get_by_label('Часовой пояс календаря').fill('Europe/Moscow');p.get_by_role('button',name='Применить',exact=True).click();p.locator('.calOptions summary').click()
    p.get_by_text('UI QA edited task',exact=True).click();modal.get_by_role('button',name='Удалить',exact=True).click();expect(modal).to_have_count(0)
    p.get_by_role('button',name='Месяц',exact=True).click();p.set_viewport_size({'width':390,'height':844});assert p.locator('.astridCalendar').evaluate('e=>e.scrollWidth<=e.clientWidth+2');p.set_viewport_size({'width':1400,'height':1000})
    assert not err,err
    d=c.new_page();d.on('pageerror',lambda e:err.append(str(e)));d.add_init_script("localStorage.setItem('astrid.calendar.date','2027-01-14');localStorage.setItem('astrid.calendar.tz','Europe/Moscow');window.astridCalendarOpen={mode:'month',date:'2027-01-14'}")
    d.goto(f'http://127.0.0.1:{server.server_port}/dsh.html');d.evaluate("document.title='FRID DSH Calendar Preview'")
    expect(d.locator('.calx')).to_be_visible();expect(d.locator('.cx-aside')).to_contain_text('Демо: Гистология')
    d.evaluate("let x=document.createElement('div');x.textContent='ТЕСТОВЫЙ ПРОФИЛЬ · HTTP FIXTURE';x.style='position:fixed;right:12px;bottom:12px;font:11px monospace;color:#aaa;z-index:10';document.body.append(x)");d.mouse.move(1390,990);d.wait_for_timeout(200);d.screenshot(path=str(ROOT/'FRID-DSH-calendar.png'))
    d.get_by_role('button',name='Обсудить день',exact=True).click()
    assert d.evaluate("window.__calendarDraft.options.whenDraftExists==='append'&&window.__calendarDraft.options.prompt.includes('2027-01-14')")
    # Event handoff to week when Calendar is already mounted, then day.
    d.evaluate("window.astridCalendarOpen={mode:'week',date:'2027-01-14'};window.dispatchEvent(new Event('astrid:openCalendar'))")
    expect(d.locator('.cx-hourcol')).to_have_count(7);assert d.evaluate('window.astridCalendarOpen===undefined')
    d.locator('.cx-scroll').evaluate('e=>e.scrollTop=6*56');d.mouse.move(1390,990);d.screenshot(path=str(ROOT/'FRID-DSH-week.png'))
    d.evaluate("window.astridCalendarOpen={mode:'month',date:'2027-01-14'};window.dispatchEvent(new Event('astrid:openCalendar'))")
    expect(d.locator('.cx-day.selected .cx-day-number')).to_have_text('14')
    d.get_by_role('button',name='+ Задача',exact=True).click();m=d.locator('.cx-modal');expect(m).to_be_visible();m.get_by_label('Название',exact=True).fill('UI QA task');m.get_by_role('button',name='Сохранить',exact=True).click();expect(m).not_to_be_visible();expect(d.locator('.cx-aside')).to_contain_text('UI QA task')
    d.get_by_role('button',name='Завершить: UI QA task',exact=True).click();expect(d.get_by_role('button',name='Вернуть: UI QA task',exact=True)).to_be_visible()
    d.set_viewport_size({'width':390,'height':844});d.mouse.move(380,840);d.screenshot(path=str(ROOT/'FRID-DSH-mobile.png'));assert d.locator('.calx').evaluate('e=>e.scrollWidth<=e.clientWidth+2')
    assert not err,err
    print('Preview directory:',ROOT)
    print('PASS: actual native CalendarWorkspace and actual DSH organizer render; fixture RPC calls',calls,'; no JS errors.')
    b.close()
finally:server.shutdown()
