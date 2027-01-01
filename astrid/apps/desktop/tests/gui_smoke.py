"""Chromium webview smoke test using the real Python JSON-line backend.

No user profile is opened. Tauri's invoke transport is replaced by a narrow
Playwright binding to the same core.api.desktop.serve entry point, so this
tests the rendered production bundle and real SQLite behavior (not Rust).
Run after npm run build with Python deps from the app's requirements.lock and
playwright installed; set CHROMIUM_EXECUTABLE for an existing Chromium.
"""
import contextlib
import functools
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from datetime import date, timedelta
from playwright.sync_api import sync_playwright

HERE=Path(__file__).resolve().parents[1]
ROOT=HERE.parents[1]
OUT=Path(os.environ.get('ASTRID_QA_OUT','/tmp/astrid-desktop-qa'))
OUT.mkdir(parents=True,exist_ok=True)

def main():
    with tempfile.TemporaryDirectory(prefix='astrid-gui-smoke-') as tmp:
        proc=subprocess.Popen([sys.executable,'-c','from pathlib import Path; import sys; from core.api.desktop import serve; serve(Path(sys.argv[1]))',tmp],cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf8')
        lock=threading.Lock()
        def request(req):
            with lock:
                proc.stdin.write(json.dumps(req,ensure_ascii=False)+'\n');proc.stdin.flush()
                line=proc.stdout.readline()
                if not line:
                    raise RuntimeError('Core exited: '+proc.stderr.read())
                obj=json.loads(line)
                return obj
        def call(action,**fields):
            r=request({'op':'calendar','action':action,**fields})
            assert not r.get('error'),r
            return r
        class Handler(SimpleHTTPRequestHandler):
            def log_message(self,*a):pass
        server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(HERE/'dist')))
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        try:
            # Synthetic records in an isolated database, not the user's plans.
            current=request({'action':'day','date':''})
            assert 'date' in current,current
            d=current['date'];tomorrow=(date.fromisoformat(d)+timedelta(days=1)).isoformat()
            call('event_create',fields={'title':'Демо: лекция по биологии','start':d+'T09:00','end':d+'T10:30','timezone':'Europe/Moscow','allDay':False,'location':'Аудитория 3-06','description':'Тестовая запись'})
            call('event_create',fields={'title':'Демо: практическое занятие','start':tomorrow+'T11:00','end':tomorrow+'T12:30','timezone':'Europe/Moscow','allDay':False,'location':'Аудитория 5-41'})
            call('event_create',fields={'title':'Демо: окно для подготовки','start':d,'end':tomorrow,'timezone':'Europe/Moscow','allDay':True})
            call('task_create',fields={'title':'Демо: повторить термины','date':d,'minutes':40,'time':'18:00','done':False})
            call('task_create',fields={'title':'Демо: подготовить заметки','date':tomorrow,'minutes':None,'time':'','done':False})
            # Exercise mixed imported/manual markers in the month screenshot.
            for off,name in [(4,'Семинар'),(8,'Зачёт'),(12,'Практикум'),(18,'Подготовка')]:
                day=date.fromisoformat(d)+timedelta(days=off)
                stamp=day.strftime('%Y%m%d')
                ics='\r\n'.join(['BEGIN:VCALENDAR','VERSION:2.0','BEGIN:VEVENT','UID:gui-'+str(off),'DTSTAMP:20270101T000000Z','SUMMARY:Демо: '+name,'DTSTART;TZID=Europe/Moscow:'+stamp+'T100000','DTEND;TZID=Europe/Moscow:'+stamp+'T113000','LOCATION:Учебная аудитория','END:VEVENT','END:VCALENDAR',''])
                payload=json.dumps({'mode':'import','feed':'GUI-'+str(off),'text':ics})
                preview=call('series_preview',payload=payload)
                call('series_commit',payload=payload,token=preview['token'])
            for off,name in [(6,'Прочитать раздел'),(10,'Собрать материалы'),(15,'Повторить вопросы'),(20,'Проверить конспект')]:
                day=(date.fromisoformat(d)+timedelta(days=off)).isoformat()
                call('task_create',fields={'title':'Демо: '+name,'date':day,'minutes':30,'time':'','done':False})
            with sync_playwright() as pw:
                args={'headless':True,'args':['--no-sandbox','--disable-dev-shm-usage']}
                if os.environ.get('CHROMIUM_EXECUTABLE'):args['executable_path']=os.environ['CHROMIUM_EXECUTABLE']
                browser=pw.chromium.launch(**args)
                context=browser.new_context(viewport={'width':1400,'height':1000},locale='ru-RU',reduced_motion='reduce')
                page=context.new_page()
                errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
                page.expose_binding('__astridInvoke',lambda source,cmd,args:request(args['request']) if cmd=='calendar' else {'error':'Unsupported test command'})
                page.add_init_script("""Object.defineProperty(window,'__TAURI_INTERNALS__',{value:{invoke:(cmd,args)=>window.__astridInvoke(cmd,args)},configurable:true});""")
                page.goto('http://127.0.0.1:'+str(server.server_port),wait_until='networkidle')
                page.get_by_role('heading',name='Чем займёмся?').wait_for()
                assert page.locator('.frid-mascot').evaluate('(img)=>img.complete && img.naturalWidth>0')
                page.locator('.frid-rail').get_by_role('button',name='Календарь',exact=True).wait_for()
                page.screenshot(path=str(OUT/'desktop-home.png'),full_page=False)
                page.locator('.frid-rail').get_by_role('button',name='Календарь',exact=True).click()
                page.locator('.calCell').first.wait_for()
                assert page.locator('.frid-rail button[aria-current=page]').get_attribute('aria-label')=='Календарь'
                page.locator('.calInspector').get_by_text('Демо: лекция по биологии').wait_for()
                page.screenshot(path=str(OUT/'desktop-calendar-month.png'),full_page=False)
                print('Home and month rendered from real SQLite',flush=True)
                # Full all-day event CRUD and inclusive UI end date.
                cal=page.locator('.astridCalendar')
                cal.get_by_role('button',name='＋ Событие',exact=True).click()
                dialog=page.locator('dialog.astridCalDialog')
                dialog.get_by_label('Название').fill('GUI проверка: событие')
                dialog.get_by_label('Весь день').check()
                dialog.get_by_role('button',name='Сохранить',exact=True).click()
                dialog.wait_for(state='detached')
                cal.locator('.calInspector').get_by_text('GUI проверка: событие',exact=True).wait_for()
                cal.locator('.calInspector').get_by_text('GUI проверка: событие',exact=True).click()
                dialog.get_by_label('Название').fill('GUI проверка: изменено')
                dialog.get_by_role('button',name='Сохранить',exact=True).click()
                dialog.wait_for(state='detached')
                cal.locator('.calInspector').get_by_text('GUI проверка: изменено',exact=True).wait_for()
                page.on('dialog',lambda a:a.accept())
                cal.locator('.calInspector').get_by_text('GUI проверка: изменено',exact=True).click()
                dialog.get_by_role('button',name='Удалить',exact=True).click();dialog.wait_for(state='detached')
                cal.locator('.calInspector').get_by_text('GUI проверка: изменено',exact=True).wait_for(state='detached')
                # Day and week; task CRUD with persistence via backend range.
                cal.get_by_role('button',name='День',exact=True).click()
                cal.get_by_role('button',name='＋ Задача',exact=True).click()
                dialog.get_by_label('Название').fill('GUI проверка: задача')
                dialog.get_by_label('Длительность, мин').fill('25')
                dialog.get_by_role('button',name='Сохранить',exact=True).click();dialog.wait_for(state='detached')
                cal.get_by_text('GUI проверка: задача',exact=True).wait_for()
                cal.get_by_role('checkbox',name='Выполнить GUI проверка: задача').click()
                cal.get_by_role('checkbox',name='Возобновить GUI проверка: задача').wait_for()
                data=call('range',start=d,end=tomorrow,timezone='Europe/Moscow')
                assert any(t['title']=='GUI проверка: задача' and t['done'] for t in data['tasks'])
                cal.get_by_text('GUI проверка: задача',exact=True).click()
                dialog.get_by_label('Название').fill('GUI проверка: готово')
                dialog.get_by_role('button',name='Сохранить',exact=True).click();dialog.wait_for(state='detached')
                cal.get_by_text('GUI проверка: готово',exact=True).wait_for()
                page.screenshot(path=str(OUT/'desktop-calendar-day.png'),full_page=False)
                cal.get_by_role('button',name='Неделя',exact=True).click()
                cal.locator('.calWeekDay').nth(6).wait_for()
                page.screenshot(path=str(OUT/'desktop-calendar-week.png'),full_page=False)
                # Correct timezone reprojection; actual backend data, not JS guessed conversion.
                cal.locator('.calOptions summary').click()
                cal.get_by_label('Часовой пояс календаря').fill('UTC')
                cal.get_by_role('button',name='Применить',exact=True).click()
                cal.get_by_role('button',name='День',exact=True).click()
                cal.get_by_role('button',name='06:00–07:30 Демо: лекция по биологии Аудитория 3-06').wait_for()
                # Persisted task and zone after browser reload.
                page.reload(wait_until='networkidle');page.locator('.frid-rail').get_by_role('button',name='Календарь',exact=True).click()
                cal=page.locator('.astridCalendar')
                # The FRID calendar restores the selected view and does not
                # duplicate Day records in the inspector. Verify persistence there
                # first, then switch to Month for the inspector edit scenario.
                cal.locator('.calDay').get_by_text('GUI проверка: готово',exact=True).wait_for()
                assert cal.get_by_role('button',name='День',exact=True).get_attribute('aria-pressed')=='true'
                cal.get_by_role('button',name='Месяц',exact=True).click()
                cal.locator('.calInspector').get_by_text('GUI проверка: готово',exact=True).wait_for()
                assert cal.get_by_label('Часовой пояс календаря').input_value()=='UTC'
                cal.locator('.calInspector').get_by_text('GUI проверка: готово',exact=True).click()
                dialog.get_by_role('button',name='Удалить',exact=True).click();dialog.wait_for(state='detached')
                # Reminder/materials legacy agenda remains present independently.
                page.locator('.legacySchedule>summary').click()
                page.locator('.legacySchedule .agenda').get_by_text('Демо: лекция по биологии',exact=True).wait_for()
                # Narrow layout: horizontal week scroll is contained, month remains readable.
                page.set_viewport_size({'width':390,'height':844})
                cal.get_by_role('button',name='Месяц',exact=True).click()
                page.evaluate('window.scrollTo(0,0)');page.screenshot(path=str(OUT/'desktop-calendar-mobile.png'),full_page=True)
                body_width=page.evaluate('document.documentElement.scrollWidth')
                assert body_width<=395,body_width
                # Old timetable and series creation remain available from the upgraded calendar.
                page.set_viewport_size({'width':1400,'height':1000})
                page.get_by_role('button',name='+ Учебная серия',exact=True).click()
                old_dialog=page.get_by_role('dialog',name='Новое событие',exact=True)
                old_dialog.get_by_label('Название').fill('Демо: учебная серия QA')
                old_dialog.get_by_label('Повторение').select_option('DAILY')
                old_dialog.get_by_label('Число занятий с учётом первого').fill('2')
                old_dialog.get_by_role('button',name='Предпросмотр').click()
                old_dialog.get_by_role('button',name='Подтвердить').wait_for()
                old_dialog.get_by_role('button',name='Подтвердить').click()
                old_dialog.wait_for(state='hidden')
                actual=call('range',start=d,end=(date.fromisoformat(d)+timedelta(days=2)).isoformat(),timezone='Europe/Moscow')
                assert len([e for e in actual['events'] if e['title']=='Демо: учебная серия QA' and e['recurring']])==2
                # Imported fixture snapshot preview is still discoverable and cancelable.
                page.get_by_role('button',name='Ещё',exact=True).click()
                page.locator('#more-actions summary').filter(has_text='Учебные снимки').click()
                page.get_by_role('button',name='Расписание',exact=True).click()
                page.get_by_role('button',name='Отмена',exact=True).wait_for()
                page.get_by_role('button',name='Отмена',exact=True).click()
                print('PASS: existing series preview/commit and snapshot preview/cancel.',flush=True)
                assert not errors,errors
                print('PASS: event create/update/delete, task create/complete/update/delete, day/week/month, timezone projection, reload persistence, legacy agenda, responsive width; real core IPC.',flush=True)
                browser.close()
        finally:
            server.shutdown()
            with contextlib.suppress(Exception):proc.stdin.close()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
if __name__=='__main__':main()
