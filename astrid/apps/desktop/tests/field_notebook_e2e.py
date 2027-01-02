"""Production Desktop route + actual JSONL core. Input media is Chromium synthetic, not a physical mic."""
import json, tempfile, subprocess, threading, functools, os, sys, base64, io, wave
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
here=Path(__file__).resolve().parents[1]
core=Path(os.environ.get('ASTRID_QA_CORE',here.parents[1]))
out=Path(os.environ.get('ASTRID_QA_OUT','/tmp/astrid-product/qa'));out.mkdir(parents=True,exist_ok=True)
class H(SimpleHTTPRequestHandler):
 def log_message(self,*a): pass
with tempfile.TemporaryDirectory() as tmp:
 proc=subprocess.Popen([os.getenv('ASTRID_QA_PYTHON',sys.executable),'-c','from pathlib import Path;import sys;from core.api.desktop import serve;serve(Path(sys.argv[1]))',tmp],cwd=core,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf8')
 lock=threading.Lock()
 def call(cmd,args):
  assert cmd=='calendar'
  with lock:
   proc.stdin.write(json.dumps(args['request'])+'\n');proc.stdin.flush()
   a=proc.stdout.readline()
   if not a:raise RuntimeError('core died '+proc.stderr.read())
   val=json.loads(a)
   if isinstance(val,dict) and val.get("error"):print("RPC failure",args["request"].get("op"),args["request"].get("action"),val,flush=True)
   return val
 server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=str(here/'dist')));threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   br=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
   ctx=br.new_context(viewport={'width':1440,'height':900},locale='ru-RU',permissions=['microphone'],accept_downloads=True)
   p=ctx.new_page();p.set_default_timeout(10000);errors=[];p.on('pageerror',lambda e: errors.append(str(e)))
   p.expose_binding('__astridInvoke',lambda source,cmd,args:call(cmd,args))
   p.add_init_script("window.__TAURI_INTERNALS__={invoke:(c,a)=>window.__astridInvoke(c,a)}")
   p.goto('http://127.0.0.1:'+str(server.server_port),wait_until='networkidle')
   def get(n):return p.get_by_role('button',name=n,exact=True)
   def shot(n):p.screenshot(path=str(out/(n+'.png')))
   p.get_by_role('region',name='Сводка Companion').wait_for();get('Обновить сводку').click()
   get('Полевой журнал').click();p.get_by_role('heading',name='Полевая запись').wait_for()
   assert p.evaluate("document.documentElement.dataset.astridTheme==='dark'&&getComputedStyle(document.querySelector('astrid-field')).getPropertyValue('--p').trim()==='#161719'")
   p.get_by_label('Название записи',exact=True).fill('Проба записи · учебный пример');shot('01-capture-desktop')
   get('Начать запись').click();get('Пауза').wait_for();assert p.evaluate("window.AstridField.presence.current().state")=='listen';p.wait_for_timeout(1500);get('Пауза').click();get('Продолжить').wait_for();get('Продолжить').click()
   p.locator('.frid-rail').get_by_role('button',name='Календарь',exact=True).click();p.get_by_role('region',name='Активная запись ASTRID').wait_for()
   get('Пауза записи').click();get('Продолжить запись').click()
   p.locator('.frid-rail').get_by_role('button',name='Обзор',exact=True).click();get('Полевой журнал').click();get('Пауза').wait_for()
   p.get_by_label('Подпись метки',exact=True).fill('Тестовая отметка');get('Добавить отметку').click()
   from PIL import Image,ImageDraw
   pic=Image.new('RGB',(480,100),'white');ImageDraw.Draw(pic).text((15,18),'LECTURE SAMPLE 123',fill='black',font_size=32);buf=io.BytesIO();pic.save(buf,format='PNG');png=buf.getvalue()
   p.get_by_label('Фото к отметке',exact=True).set_input_files({'name':'QA-board.png','mimeType':'image/png','buffer':png});p.get_by_text('2 отметок',exact=False).wait_for();shot('02-live-recording')
   get('Завершить').click();p.get_by_role('heading',name='Карточка записи').wait_for()
   p.get_by_label('Импорт расшифровки VTT / JSON',exact=True).set_input_files({'name':'fixture.vtt','mimeType':'text/vtt','buffer':b'WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nSynthetic speech test\n'})
   p.get_by_role('heading',name='Расшифровка',exact=True).wait_for();p.get_by_text('Исправить фрагмент',exact=True).click()
   p.get_by_label('Фраза 00:00',exact=True).fill('Синтетическая расшифровка для проверки');get('Сохранить версию').click()
   p.get_by_text('Сравнить две последние версии',exact=False).wait_for();get('Предложить задачу').click()
   p.get_by_role('dialog').get_by_label('Название',exact=True).fill('Проверить понятие в учебнике');get('Подтвердить').click()
   with p.expect_download() as dl:get('Скачать исходное аудио').click()
   assert Path(dl.value.path()).stat().st_size>100
   get('Связать с общей базой').click();p.get_by_text('Ссылка и метаданные сохранены',exact=False).wait_for()
   get('Синхронизировать оригинал и фрагменты').click();p.wait_for_timeout(500);print('sync UI:',p.locator('astrid-field').locator('#field-status').inner_text(),flush=True);p.get_by_text('Проверен оригинал',exact=False).wait_for();get('Открыть текст из общей базы').click();p.get_by_role('dialog').get_by_text('Синтетическая расшифровка',exact=False).wait_for();get('Закрыть').click();
   shot('03-transcript');p.reload(wait_until='networkidle');get('Полевой журнал').click();get('История').click();p.get_by_role('button',name='Проверить понятие в учебнике',exact=False).wait_for();shot('04-history')
   get('Память').click();p.get_by_role('searchbox',name='Поиск в памяти').fill('Проба записи');get('Найти').click();p.get_by_text('Проба записи · учебный пример',exact=True).first.wait_for()
   get('Поручения').click();p.get_by_label('Инструмент',exact=True).select_option('memory.search');p.get_by_label('Параметры JSON').fill('{"query":"Проба записи"}');get('Поставить в очередь').click()
   p.locator('astrid-field').locator('.row strong').filter(has_text='memory.search').wait_for();shot('05-runs')
   p.set_viewport_size({'width':390,'height':844});get('История').click();assert p.evaluate('document.documentElement.scrollWidth')<=393;shot('06-orbit-history')
   get('Система').click();p.get_by_label('Тема',exact=True).select_option('light');assert p.evaluate("document.documentElement.dataset.astridTheme==='light'&&getComputedStyle(document.querySelector('astrid-field')).getPropertyValue('--p').trim()==='#fafaf8'");shot('07-settings-light')
   field=p.locator('astrid-field');field.get_by_text('Приватность и разрешения',exact=True).click();p.get_by_label('Правило доступа').select_option('class:external');get('Запретить выбранное').click();field.get_by_text('Запрет сохранён',exact=True).wait_for();field.get_by_text('Приватность и разрешения',exact=True).click();p.get_by_label('Правило доступа').select_option('class:external');field.get_by_text('Действует явный запрет',exact=True).wait_for()
   p.set_viewport_size({'width':1440,'height':900})
   get('Мастерская').click()
   from reportlab.pdfgen import canvas
   pdf=io.BytesIO();cc=canvas.Canvas(pdf);cc.drawString(40,700,'Page one / fixture');cc.showPage();cc.drawString(40,700,'Two / geometry');cc.save()
   p.get_by_label('Открыть локальный PDF',exact=True).set_input_files({'name':'QA-source.pdf','mimeType':'application/pdf','buffer':pdf.getvalue()})
   p.wait_for_function("""document.querySelector('astrid-field').shadowRoot.querySelector('textarea[aria-label="Текст страницы"]')?.value.includes('Page one')""")
   p.get_by_label('Поиск в PDF',exact=True).fill('geometry');get('Найти в документе').click();get('Совпадение · с. 2').click()
   p.wait_for_function("""document.querySelector('astrid-field').shadowRoot.querySelector('textarea[aria-label="Текст страницы"]')?.value.includes('geometry')""")
   p.get_by_label('Текст аннотации PDF',exact=True).fill('Схема для семинара');get('Добавить закладку').click();get('С. 2 · Схема для семинара').wait_for()
   p.once('dialog',lambda a:a.accept());get('В контекст агента').click();p.get_by_text('Переданы страница',exact=False).wait_for();shot('08-workspace-pdf')
   p.get_by_label('Подпись фрагмента PDF').fill('Фрагмент контрольной страницы');p.get_by_label('Справа %').fill('50');get('Сохранить фрагмент для OCR').click();p.get_by_text('Сохранено в общей базе, страница 2.',exact=True).wait_for();get('Запросить OCR фрагмента').click();p.get_by_text('Поручение OCR:',exact=False).wait_for()
   get('HTML').click();p.get_by_label('Исходный HTML').fill('<h1>Проверенный конспект</h1><script>window.bad=true</script>');get('Предпросмотр HTML').click();assert p.get_by_label('Безопасный предпросмотр HTML').inner_text()=='Проверенный конспект';assert not p.evaluate('window.bad===true')
   get('Сохранить версию HTML').click();get('Конспект').last.wait_for();get('Схемы').click();p.get_by_label('Фигура',exact=True).select_option('Прямоугольник');board=p.get_by_role('img',name='Поле схемы');board.scroll_into_view_if_needed();box=board.bounding_box();x,y=box['x']+10,box['y']+10;p.mouse.move(x,y);p.mouse.down();p.mouse.move(x+100,y+60);p.mouse.up()
   get('Новый слой').click();get('Сохранить схему').click();get('● Основной').wait_for()
   with p.expect_download() as drawn:get('Скачать SVG').click()
   assert '<rect' in Path(drawn.value.path()).read_text() and 'Слой 2' in Path(drawn.value.path()).read_text()
   with p.expect_download() as drawn_png:get('Скачать PNG схемы').click()
   assert Path(drawn_png.value.path()).read_bytes()[:8]==b'\x89PNG\r\n\x1a\n'
   get('Память').click();get('Создать объект').click();dlg=p.get_by_role('dialog');dlg.get_by_label('Тип объекта').select_option('Memory');dlg.get_by_label('Название нового объекта').fill('Личное, тест');dlg.get_by_label('Характер записи').select_option('inference');dlg.get_by_label('Личная запись').check();get('Сохранить в общей базе').click()
   p.get_by_text('Личное, тест',exact=True).wait_for();p.get_by_text('Личное, тест',exact=True).click();row=p.locator('details.row').filter(has=p.get_by_text('Личное, тест',exact=True));row.get_by_role('button',name='Открыть карточку').click();dlg=p.get_by_role('dialog');assert dlg.get_by_label('Исключить из выдачи агента').is_checked();get('Закрыть').click();shot('09-object-library')
   for memname in ['Дубль заметки А','Дубль заметки Б']:
    get('Создать объект').click();dlg=p.get_by_role('dialog');dlg.get_by_label('Тип объекта').select_option('Note');dlg.get_by_label('Название нового объекта').fill(memname);get('Сохранить в общей базе').click();p.get_by_text('Создано: '+memname,exact=True).wait_for()
   field.get_by_text('Объединение записей и индекс',exact=True).click();p.get_by_label('Найти дубликаты по названию').fill('Дубль заметки');get('Сравнить дубликаты').click();p.get_by_label('Основная запись').wait_for();p.once('dialog',lambda d:d.accept());get('Объединить выбранные записи').click();get('Восстановить из корзины').wait_for();get('Восстановить из корзины').click()
   field=p.locator('astrid-field');field.get_by_role('button',name='Учёба',exact=True).click()
   p.get_by_role('heading',name='Учебная тетрадь').wait_for()
   if p.get_by_label('Название дисциплины',exact=True).count():
    p.get_by_label('Название дисциплины').fill('Учебный пример');get('Создать дисциплину').click()
   field.get_by_text('Банк вопросов',exact=True).click();p.get_by_label('Источник вопросов',exact=True).fill('Локальный фиктивный источник, с. 2');p.get_by_label('Вопросы и эталоны').fill('Сколько углов у треугольника?\tТри');get('Добавить вопросы').click();get('Начать тренировку').click();get('Показать эталон').click();field.get_by_text('Три',exact=True).wait_for();get('Нужно повторить').click();field.get_by_text('Тренировка завершена:',exact=False).wait_for();field.get_by_text('Оценки и динамика',exact=True).click();p.get_by_label('Название оценённой работы',exact=True).fill('Проверка расчёта');p.get_by_label('Полученные баллы').fill('80');get('Добавить результат').click();field.get_by_text('Оценки и динамика',exact=True).click();field.get_by_text('Среднее с весами: 80.0%',exact=True).wait_for();shot('11-study-notebook')
   def ex(mode,title):
    field.get_by_text('Авторские упражнения с источником',exact=True).click();p.get_by_label('Тип упражнения',exact=True).select_option(mode);p.get_by_label('Вопрос упражнения',exact=True).fill(title);p.get_by_label('Учебный источник упражнения',exact=True).fill('Локальный фиктивный источник, с. 2')
   def exopen(title):
    p.get_by_label('Задание тренажёра').locator('option').filter(has_text=title).wait_for(state='attached');opts=p.get_by_label('Задание тренажёра').locator('option').all_text_contents();p.get_by_label('Задание тренажёра').select_option(label=next(t for t in opts if t.endswith(' · '+title)));get('Открыть упражнение').click()
   ex('formula','Площадь квадрата со стороной два метра');p.get_by_label('Эталонное значение').fill('4');p.get_by_label('Обозначение единицы').fill('м²');get('Сохранить упражнение').click();exopen('Площадь квадрата со стороной два метра')
   p.get_by_label('Моё число').fill('4');p.get_by_label('Моя единица').fill('м');get('Проверить упражнение').click();field.get_by_text('Пока нет. Эталон:',exact=False).wait_for();exopen('Площадь квадрата со стороной два метра');p.get_by_label('Моё число').fill('4,0');p.get_by_label('Моя единица').fill('м²');get('Проверить упражнение').click();field.get_by_text('Верно. Источник:',exact=False).wait_for()
   ex('pairs','Сопоставить фигуры');p.get_by_label('Пары соответствий').fill('Квадрат\tЧетыре\nТреугольник\tТри');get('Сохранить упражнение').click();exopen('Сопоставить фигуры');p.get_by_label('Пара для Квадрат').select_option('Четыре');p.get_by_label('Пара для Треугольник').select_option('Три');get('Проверить упражнение').click();field.get_by_text('Верно. Источник:',exact=False).wait_for()
   ex('choice','Сколько сторон у квадрата');p.get_by_label('Варианты ответа').fill('Три\nЧетыре');p.get_by_label('Номер верного варианта').fill('2');get('Сохранить упражнение').click();exopen('Сколько сторон у квадрата');p.get_by_label('Мой вариант').select_option(label='Четыре');get('Проверить упражнение').click();field.get_by_text('Верно. Источник:',exact=False).wait_for()
   ex('image','Опознать учебную карточку');p.get_by_label('Фотография для тренировки',exact=True).set_input_files({'name':'QA-board.png','mimeType':'image/png','buffer':png});p.get_by_label('Допустимые ответы по изображению').fill('Учебная карточка');get('Сохранить упражнение').click();exopen('Опознать учебную карточку');picture=field.get_by_role('img',name='Учебный объект для распознавания');picture.wait_for();assert picture.evaluate('(img)=>img.decode().then(()=>img.naturalWidth)')==480;p.get_by_label('Название на изображении').fill('Учебная карточка');get('Проверить упражнение').click();field.get_by_text('Верно. Источник:',exact=False).wait_for();shot('13-study-practicum')
   field.get_by_role('button',name='Органайзер',exact=True).click();field.get_by_role('heading',name='Доска работы',exact=True).wait_for()
   def boardTask(title,parent=None):
    field.get_by_text('Новая задача с зависимостью',exact=True).click();p.get_by_label('Название задачи доски').fill(title)
    if parent:p.get_by_label('Задача-предшественник').select_option(label=parent)
    get('Добавить задачу на доску').click();field.get_by_label('Карточка '+title,exact=True).wait_for()
   boardTask('Собрать исходники');boardTask('Проверить сборку','Собрать исходники')
   def moveTask(title,state):
    p.get_by_label('Статус '+title,exact=True).select_option(state);get('Перенести '+title).click()
   moveTask('Проверить сборку','done');field.get_by_text('Сначала завершите: Собрать исходники',exact=True).wait_for();moveTask('Собрать исходники','done');field.get_by_label('Колонка Готово').get_by_text('Собрать исходники',exact=True).wait_for();moveTask('Проверить сборку','doing');field.get_by_label('Колонка В работе').get_by_text('Проверить сборку',exact=True).wait_for();shot('14-project-board')
   field.get_by_text('Что требует внимания',exact=True).click();p.get_by_label('Дата обзора').fill('2027-01-02');get('Проверить даты и конфликты').click();field.get_by_text('Обзор 2027-01-02',exact=True).wait_for()
   field.get_by_role('button',name='Мастерская',exact=True).click();get('Код и версии').click();p.get_by_label('Открыть файл с кодом',exact=True).set_input_files({'name':'QA-example.py','mimeType':'text/plain','buffer':b'color = "mono"\n'});p.get_by_label('Редактор исходного кода').fill('color = "paper"\n');assert '+ color = "paper"' in p.get_by_label('Различия кода').inner_text();get('Зафиксировать версию кода').click();p.get_by_label('Версия исходника').get_by_text('v2',exact=False).count();p.once('dialog',lambda d:d.accept());get('Восстановить выбранную версию').click();p.wait_for_function("""document.querySelector('astrid-field').shadowRoot.querySelector('textarea[aria-label="Редактор исходного кода"]')?.value.includes('mono')""");shot('12-developer-versions')
   import office_roundtrip;office_roundtrip.exercise(p,field,get,shot)
   p.locator('.frid-rail').get_by_role('button',name='Календарь',exact=True).click();nav=p.get_by_role('navigation',name='Вид календаря');nav.get_by_role('button',name='Год').click();p.locator('.calYear button').first.wait_for();p.wait_for_function("""document.querySelector('.calYear button')&&!document.querySelector('.calYear button').disabled""",timeout=45000);assert p.locator('.calYear button').count()==12;shot('10-organizer-year')
   for view in ['Список','Расписание','Шкала','День','Неделя','Месяц']:
    nav.get_by_role('button',name=view,exact=True).click();p.wait_for_function("""!document.querySelector('.calLoading')""");assert nav.get_by_role('button',name=view,exact=True).get_attribute('aria-pressed')=='true'
   if errors:raise AssertionError(errors)
   print('PASS: Vite desktop -> real Python core; record/pause/resume, mark/photo, VTT version, linked Task, binary download, reload, runtime save/search/enqueue, 390 px, light, zero page errors')
   br.close()
 finally:
  proc.stdin.close();proc.wait(timeout=15);server.shutdown()
