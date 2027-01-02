"""Run from production Chromium/Tauri-test host. All dates and private records are synthetic."""
from pathlib import Path
import io, json, sqlite3, zipfile, wave, hashlib
def exercise(p, field, get, shot):
 def inside(summary):
  field.get_by_text(summary,exact=True).click()
 def fill(name,value):
  p.get_by_label(name,exact=True).fill(str(value))
 def rpc(action,args=None):
  return p.evaluate("([action,args])=>document.querySelector('astrid-field').rpc(action,args||{})",[action,args])
 def save(kind,title,meta=None,private=False):
  return rpc('entity.save',{'entity':{'kind':kind,'title':title,'meta':meta or {},'private':private},'requestId':p.evaluate('crypto.randomUUID()')})['entity']
 def choices(title):
  p.once('dialog',lambda d:d.accept());get(title).click()
 field.get_by_role('button',name='Органайзер',exact=True).click();inside('Повторяющиеся задачи')
 fill('Название серии задач','QA Цикл');fill('Первая дата повторов','2027-03-22');fill('Последняя дата серии','2027-04-05')
 p.get_by_label('Частота повторения').select_option('weekly');get('Создать серию задач').click();inside('Повторяющиеся задачи');get('Показать даты QA Цикл').click()
 for d in ['2027-03-22','2027-03-29','2027-04-05']: p.get_by_label('Дата '+d,exact=True).wait_for()
 choices('Создать выбранные экземпляры');field.get_by_text('Создано: 3',exact=False).wait_for()
 tasks=rpc('entity.list',{'kind':'Task','query':'QA Цикл','limit':100})['items'];series=next(t for t in tasks if t['meta'].get('status')=='template')
 assert sorted(t['meta']['seriesOccurrence'] for t in tasks if t['meta'].get('seriesId')==series['id'])==['2027-03-22','2027-03-29','2027-04-05']
 assert p.evaluate("AstridField.cycle.offsets('2027-03-28','02:30','Europe/Berlin').length")==0
 assert p.evaluate("AstridField.cycle.offsets('2027-10-31','02:30','Europe/Berlin').length")==2
 inside('Расписание числитель / знаменатель')
 for n,v in [('Постоянный источник расписания','QA parity'),('Понедельник числителя','2027-03-22'),('Начало периода расписания','2027-03-22'),('Конец периода расписания','2027-04-12'),('Часовой пояс расписания','Europe/Berlin'),('Чередующиеся занятия TSV','a\tN\t1\t10:00\t11:00\tQA числитель\tA\t2027-04-05\nb\tD\t1\t10:00\t11:00\tQA знаменатель\tB')]:fill(n,v)
 get('Проверить чередование занятий').click();get('Импортировать показанные изменения').wait_for();shot('16-schedule-preview');choices('Импортировать показанные изменения')
 p.wait_for_function("document.querySelector('astrid-field').shadowRoot.querySelector('#field-status')?.textContent.includes('Сохранено событий')")
 r=p.evaluate("document.querySelector('astrid-field').calendarRpc('range',{start:'2027-03-22',end:'2027-04-13',timezone:'Europe/Berlin'})")
 events=[(e['title'],e['start'][:16],e['startUtc'][:16]) for e in r['events'] if e['title'].startswith('QA')]
 assert events==[('QA числитель','2027-03-22T10:00','2027-03-22T09:00'),('QA знаменатель','2027-03-29T10:00','2027-03-29T08:00'),('QA знаменатель','2027-04-12T10:00','2027-04-12T08:00')],events
 inside('Этапы и шаблоны проектов');fill('Название шаблона проекта','QA Шаблон');fill('Этапы шаблона проекта','Анализ\nСборка');fill('Задачи шаблона проекта','Анализ\t0\tQA Разбор\nСборка\t3\tQA Сборка')
 get('Сохранить шаблон проекта').click();inside('Этапы и шаблоны проектов');fill('Имя проекта из QA Шаблон','QA Проект-копия');fill('Дата начала проекта QA Шаблон','2027-04-12');choices('Создать проект из QA Шаблон');inside('Этапы и шаблоны проектов');get('Создать недостающие задачи QA Проект-копия').click();field.get_by_text('Снимок шаблона развёрнут',exact=True).wait_for()
 projects=rpc('entity.list',{'kind':'Project','query':'QA Проект-копия'})['items'];pr=projects[0];actual=rpc('entity.list',{'kind':'Task','query':'QA ','limit':100})['items'];stages={t['meta']['due']:t['title'] for t in actual if t['meta'].get('projectId')==pr['id']}
 assert stages=={'2027-04-12':'QA Разбор','2027-04-15':'QA Сборка'},stages
 inside('Этапы и шаблоны проектов');shot('17-project-template')
 field.get_by_role('button',name='Учёба',exact=True).click()
 if p.get_by_label('Название дисциплины',exact=True).count():
  fill('Название дисциплины','QA Шкала');get('Создать дисциплину').click()
 subject=p.get_by_label('Дисциплина тетради').input_value();save('Grade','QA контрольная',{'subjectId':subject,'category':'control','score':40,'maximum':100,'weight':1});save('Grade','QA СРО',{'subjectId':subject,'category':'sro','score':100,'maximum':100,'weight':1})
 field.get_by_role('button',name='Учёба',exact=True).click();inside('Правила оценивания и задолженности');fill('Источник правил оценивания','QA: условное правило теста');fill('Вес категории СРО',30);fill('Вес категории Контрольная',70);fill('Порог работы Контрольная',50);get('Сохранить правила оценивания').click();inside('Правила оценивания и задолженности');p.get_by_text('Категорийный результат: 58.00%',exact=True).wait_for();p.get_by_text('40.0% < 50%',exact=True).wait_for()
 fill('Срок пересдачи QA контрольная','2027-04-20');get('Сохранить срок QA контрольная').click();inside('Правила оценивания и задолженности');p.get_by_text('Срок: 2027-04-20',exact=True).wait_for();shot('18-grades');choices('Добавить задачу пересдачи QA контрольная');field.get_by_text('Срок пересдачи связан с задачей',exact=True).wait_for();assert any(t['meta'].get('due')=='2027-04-20' for t in rpc('entity.list',{'kind':'Task','query':'Пересдача · QA контрольная'})['items'])
 field.get_by_role('button',name='Запись',exact=True).click();audio=io.BytesIO()
 with wave.open(audio,'wb') as w: w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(b'\0\0'*16000*6)
 fill('Название записи','QA точные цитаты')
 p.get_by_label('Импорт аудио',exact=True).set_input_files({'name':'QA-capture.wav','mimeType':'audio/wav','buffer':audio.getvalue()})
 p.get_by_role('heading',name='Карточка записи').wait_for()
 text='WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nОпределение: пробная цитата.\n\n00:00:02.000 --> 00:00:04.000\nДомашнее задание: страница 12.\n'
 p.get_by_label('Импорт расшифровки VTT / JSON',exact=True).set_input_files({'name':'QA.vtt','mimeType':'text/vtt','buffer':text.encode()})
 p.get_by_role('heading',name='Расшифровка').wait_for();inside('Структура из точных цитат');get('Разобрать расшифровку по источникам').click();p.get_by_text('Упомянутые страницы: 12',exact=True).wait_for(state='attached');p.get_by_text('Упомянутые страницы: 12',exact=True).wait_for();shot('19-transcript-outline')
 get('Сохранить выбранные цитаты в конспект').click();p.get_by_text('Сохранено точных цитат: 2',exact=True).wait_for()
 note=p.evaluate("AstridField.all(document.querySelector('astrid-field').db,'Note').then(a=>a.find(x=>x.title==='QA точные цитаты · выписки'))")
 assert len(note['sources'])==2 and all(x['segmentId'] and x['version'] for x in note['sources'])
 assert 'Определение: пробная цитата.' in note['body'] and 'Домашнее задание: страница 12.' in note['body']
 field.get_by_role('button',name='Мастерская',exact=True).click();get('HTML').click();inside('Изолированный JavaScript')
 p.get_by_label('Разрешить один локальный текстовый ресурс').set_input_files({'name':'QA.txt','mimeType':'text/plain','buffer':b'payload'})
 fill('JavaScript в песочнице','resources["QA.txt"] + "!" + [typeof fetch,typeof window,typeof document,typeof require,typeof __TAURI_INTERNALS__].join(",")')
 choices('Запустить только этот скрипт');p.get_by_text('payload!undefined,undefined,undefined,undefined,undefined',exact=True).wait_for();shot('20-js-isolation')
 fill('JavaScript в песочнице','while(true){}');choices('Запустить только этот скрипт');p.get_by_text('Остановлено:',exact=False).wait_for();assert not p.evaluate('window.bad===true')
 field.get_by_role('button',name='Система',exact=True).click();inside('Исключённые папки');fill('Исключённые пути','C:\\QA\\private');choices('Сохранить исключённые папки');field.get_by_text('Правила исключённых папок сохранены',exact=True).wait_for()
 secret=save('Note','QA PRIVATE SECRET',{'sourcePath':'C:\\QA\\private\\note.txt'},True)
 assert not any(t['id']==secret['id'] for t in rpc('memory.search',{'query':'QA PRIVATE SECRET'})['items'])
 inside('Экспорт профиля SQLite');p.once('dialog',lambda d:d.accept())
 with p.expect_download(timeout=60000) as dl:get('Экспортировать всю общую базу').click()
 with sqlite3.connect(dl.value.path()) as db:
  assert db.execute('PRAGMA integrity_check').fetchone()==('ok',)
  assert db.execute('SELECT title FROM rt_entity WHERE id=?',(secret['id'],)).fetchone()==('QA PRIVATE SECRET',)
 inside('Экспорт неотправленного локального журнала');p.once('dialog',lambda d:d.accept())
 with p.expect_download(timeout=60000) as dl:get('Экспортировать локальный журнал').click()
 with zipfile.ZipFile(dl.value.path()) as z:
  assert z.testzip() is None
  m=json.loads(z.read('manifest.json'));assert any(t['title']=='QA точные цитаты · выписки' for t in m['stores']['items'])
  for entry in m['stores']['assets']+m['stores']['parts']:
   for key in ('file','blob'):
    if key in entry: assert hashlib.sha256(z.read(entry[key]['path'])).hexdigest()==entry[key]['sha256']
 inside('Фактические токены и стоимость');fill('Тарифы моделей TSV','fixture\tqa-model\tUSD\t2\t4');get('Сохранить тарифы моделей').click();inside('Фактические токены и стоимость');assert rpc('model.prices.get')['items'][0]['model']=='qa-model';shot('21-system-owner-controls')
 print('PASS iteration2: task series, project snapshot, DST/parity/EXDATE, course-weight/debt, exactly cited transcript, guest JS blocking, profile SQLite and unsynced journal integrity; no external contacts.',flush=True)
