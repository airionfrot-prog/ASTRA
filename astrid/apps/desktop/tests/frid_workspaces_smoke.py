"""Production Vite bundle, real core JSON-line process, isolated WebView profile.
Tauri transport and physical devices are not exercised."""
import contextlib, functools, json, os, subprocess, sys, tempfile, threading, wave, io, base64
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
HERE=Path(__file__).resolve().parents[1];ROOT=HERE.parents[1]
OUT=Path(os.environ.get('ASTRID_QA_OUT','/tmp/frid-desktop-full-qa'));OUT.mkdir(parents=True,exist_ok=True)
class Handler(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
with tempfile.TemporaryDirectory(prefix='astrid-frid-ui-') as tmp:
 proc=subprocess.Popen([sys.executable,'-c','from pathlib import Path; import sys; from core.api.desktop import serve; serve(Path(sys.argv[1]))',tmp],cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf8')
 lock=threading.Lock()
 def request(req):
  with lock:
   proc.stdin.write(json.dumps(req,ensure_ascii=False)+'\n');proc.stdin.flush()
   line=proc.stdout.readline()
   if not line:raise RuntimeError('Core exited: '+proc.stderr.read())
   return json.loads(line)
 server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(HERE/'dist')))
 threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE'),args=['--no-sandbox','--disable-dev-shm-usage','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
   ctx=browser.new_context(viewport={'width':1440,'height':900},locale='ru-RU',reduced_motion='reduce',accept_downloads=True)
   p=ctx.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
   p.expose_binding('__astridInvoke',lambda source,cmd,args:request(args['request']) if cmd=='calendar' else {'error':'Unsupported test command'})
   p.add_init_script("Object.defineProperty(window,'__TAURI_INTERNALS__',{value:{invoke:(cmd,args)=>window.__astridInvoke(cmd,args)},configurable:true})")
   url='http://127.0.0.1:'+str(server.server_port)
   p.goto(url,wait_until='networkidle')
   p.get_by_role('heading',name='Чем займёмся?').wait_for()
   rail=p.locator('.frid-rail')
   def go(name):rail.get_by_role('button',name=name,exact=True).click()
   def screen(name):p.screenshot(path=str(OUT/(name+'.png')));print('Captured '+name,flush=True)
   def close(dialog=None):(dialog or p.locator('dialog[open]')).get_by_role('button',name='Закрыть',exact=True).click()
   def check_width():assert p.evaluate('document.documentElement.scrollWidth')<=p.viewport_size['width']+3
   screen('home')
   for width in (1024,768,390):
    p.set_viewport_size({'width':width,'height':844});check_width();screen('home-'+str(width))
   p.get_by_role('button',name='Список разделов').click();assert p.locator('.frid-list').is_visible()
   p.keyboard.press('Escape');assert not p.locator('.frid-list').is_visible()
   p.set_viewport_size({'width':1440,'height':900})
   p.evaluate('window.scrollTo(0,0)')
   go('Материалы');p.locator('.chips').get_by_role('button',name='＋ Заметка',exact=True).click()
   modal=p.locator('dialog[open]');modal.get_by_label('Название').fill('QA · заметка');modal.get_by_label('Текст').fill('Тестовый конспект для рабочего пространства');modal.get_by_role('button',name='Сохранить',exact=True).click();modal.wait_for(state='hidden')
   go('Материалы');p.get_by_role('button',name='QA · заметка',exact=False).last.wait_for();screen('files')
   p.reload(wait_until='networkidle');go('Материалы');p.get_by_role('button',name='QA · заметка',exact=False).last.wait_for()
   # Actual browser shelf import: local audio + timestamp + original download.
   b=io.BytesIO()
   with wave.open(b,'wb') as w:w.setparams((1,2,8000,0,'NONE','not compressed'));w.writeframes(b'\0\0'*8000)
   p.locator('input[type=file]').last.set_input_files({'name':'QA-audio.wav','mimeType':'audio/wav','buffer':b.getvalue()})
   modal=p.locator('dialog[open]');modal.get_by_role('button',name='+ Отметить время',exact=True).click();assert '[0:00]' in modal.get_by_label('Текст').input_value()
   with p.expect_download() as dl:modal.get_by_role('link',name='Скачать оригинал').click()
   assert dl.value.suggested_filename=='QA-audio.wav'
   screen('audio');modal.get_by_role('button',name='Сохранить',exact=True).click();modal.wait_for(state='hidden')
   p.locator('input[type=file]').last.set_input_files({'name':'QA-image.png','mimeType':'image/png','buffer':base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aOkkAAAAASUVORK5CYII=')})
   modal=p.locator('dialog[open]');modal.get_by_label('Подпись метки').fill('QA метка')
   modal.locator('.slideImage img').click();modal.get_by_text('QA метка',exact=True).wait_for()
   modal.get_by_role('button',name='Скрыть подписи').click();modal.get_by_text('QA метка',exact=True).wait_for(state='detached')
   modal.get_by_role('button',name='Сохранить',exact=True).click();modal.wait_for(state='hidden')
   p.locator('.wsLinks').get_by_role('button',name='Документы',exact=True).click();p.get_by_text('Локальный редактор текста и HTML',exact=True).click()
   p.get_by_label('Заголовок',exact=True).fill('QA документ');p.get_by_label('Содержание',exact=True).fill('Тест HTML <script>test</script>')
   with p.expect_download() as h:p.get_by_role('button',name='Скачать HTML').click()
   assert '&lt;script&gt;' in Path(h.value.path()).read_text()
   p.get_by_role('button',name='Сохранить копию').click();p.get_by_text('Копия сохранена в файлах').wait_for()
   screen('document')
   p.locator('.rail').get_by_role('button',name='Запись',exact=True).click()
   field=p.locator('astrid-field');field.get_by_label('Название записи').fill('QA запись с тестового устройства')
   field.get_by_role('button',name='Начать запись',exact=True).click();field.get_by_role('button',name='Завершить',exact=True).wait_for()
   p.wait_for_timeout(1200);field.get_by_role('button',name='Завершить',exact=True).click();field.get_by_text('Запись сохранена',exact=False).wait_for()
   screen('recording')
   p.locator('.frid-list').get_by_role('button',name='Веб-закладки').click();p.get_by_role('button',name='+ Ссылка',exact=True).click()
   modal=p.locator('dialog[open]');modal.get_by_label('Название').fill('QA link');modal.get_by_label('Адрес').fill('https://example.com/');modal.get_by_role('button',name='Сохранить',exact=True).click();modal.wait_for(state='hidden');p.locator('.fileList').get_by_text('QA link').wait_for()
   screen('bookmarks')
   go('Учёба');p.get_by_text('Локальные требования по предметам',exact=True).click();p.get_by_role('button',name='Локальные карточки и словарь').click();modal=p.locator('dialog[open]');modal.get_by_role('heading',name='Учебный центр').wait_for()
   modal.get_by_role('button',name='Словарь',exact=True).click()
   p.wait_for_function("document.querySelector('dialog[open]').getAttribute('aria-busy')==='false'")
   modal.get_by_role('button',name='Загрузить демо-словарь',exact=True).last.click()
   p.wait_for_function("document.querySelector('dialog[open]').getAttribute('aria-busy')==='false'")
   modal.get_by_label('Термин, форма или значение').fill('dens');modal.get_by_role('button',name='Найти',exact=True).click();p.wait_for_function("document.querySelector('dialog[open]').getAttribute('aria-busy')==='false'");modal.get_by_text('dens',exact=False).first.wait_for();screen('study')
   modal.get_by_role('button',name='Повторение',exact=False).click()
   modal.get_by_role('button',name='Показать ответ').click()
   modal.get_by_role('button',name='3 Хорошо',exact=False).click()
   modal.get_by_role('status').filter(has_text='Ответ сохранён.').wait_for()
   modal.get_by_role('button',name='Отменить ответ').click()
   modal.get_by_role('status').filter(has_text='Ответ отменён.').wait_for()
   screen('review');close(modal)
   go('Астрид');p.get_by_text('Локальные черновики поручений (без исполнения)',exact=True).click();localdraft=p.locator('details.sheet').filter(has_text='Локальные черновики поручений (без исполнения)');localdraft.get_by_label('Название',exact=True).fill('QA-поручение');localdraft.get_by_label('Что нужно сделать?').fill('Подготовить черновик конспекта для теста')
   p.get_by_role('button',name='В черновики').click();p.get_by_text('Черновик сохранён в разделе «Активность»').wait_for();screen('assistant')
   p.get_by_role('button',name='Мои поручения').click();p.get_by_text('Конспект · QA-поручение',exact=True).wait_for();screen('activity')
   go('Настройки');p.get_by_text('Интерфейс и прежние локальные заметки',exact=True).click();p.get_by_role('button',name='Создать копию ядра',exact=True).click();p.get_by_text('Копия · ',exact=False).wait_for();assert list(Path(tmp).glob('*.sqlite*')) or list(Path(tmp).rglob('*.sqlite*'))
   with p.expect_download() as d:p.get_by_role('button',name='Экспорт заметок и меток без медиа').click()
   assert d.value.suggested_filename=='astrid-notes.json'
   screen('settings')
   go('Плоттер');p.get_by_text('Прежний SVG-макет',exact=True).click();p.get_by_role('button',name='Открыть прежний SVG-макет').click();modal=p.locator('dialog[open]');modal.get_by_label('Надпись').fill('QA проверка')
   with p.expect_download() as d:modal.get_by_role('button',name='Скачать SVG',exact=False).click()
   assert d.value.suggested_filename=='ASTRID-A4.svg';screen('plotter');close(modal)
   go('Программы');p.get_by_role('heading',name='Программы').wait_for();screen('programs')
   p.set_viewport_size({'width':390,'height':844});check_width();go('Обзор');check_width();screen('mobile-home')
   go('Астрид');check_width();screen('mobile-assistant')
   assert not errors,errors
   print('PASS: home, local notes persistence, audio import/timestamp/download, image annotations, escaped document HTML, synthetic microphone capture, bookmarks, dictionary import/search/rating/undo, assistant draft/activity, SQLite backup, shelf export, plotter SVG, programs, 1440/1024/768/390px and mobile drawer.',flush=True)
   browser.close()
 finally:
  server.shutdown()
  with contextlib.suppress(Exception):proc.stdin.close()
  try:proc.wait(timeout=3)
  except subprocess.TimeoutExpired:proc.kill();proc.wait()
