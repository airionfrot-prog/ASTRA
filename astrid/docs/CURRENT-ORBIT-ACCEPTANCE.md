# ASTRID · CURRENT Desktop / ORBIT Mobile — итоговая приёмка

## Основа и объём

Владелец выбрал **CURRENT («Поток») для широкого Desktop и нативного DSH**, а для
телефона — **компактный ORBIT**. Реализована именно существующая рабочая оболочка,
не концепт-скриншот и не отдельная демонстрационная программа. Дельта подготовлена
от уже проверенного и опубликованного safe FRID commit
`34da256cbc1bc4bc94ed613cde7d0d29ec39e3de`, tree `fde5e8f2b0197981a9c5074b2053f4847819793a`.
[FRID-ACCEPTANCE](FRID-ACCEPTANCE.md) остаётся подробной приёмкой прежней базы.

Дизайн: асимметричная редакционная композиция и графитовый mesh на широком экране,
плавающая функциональная rail-капсула, отдельная настоящая история чатов и composer.
На 390 px — компактный центрированный ORBIT, меньшие отступы, удобная нижняя
навигация в standalone и штатный native drawer DSH. Настоящие кнопки, белый акцент,
тонкие рамки и 18 оригинальных SVG Pixel Mini сохранены; байты маскота совпадают
с предоставленным авторским набором в обеих оболочках. Никаких внешних AI-skill/hooks,
фальшивых CTA, данных или статусов. Рабочие документы и физические траектории не
перекрашиваются. Контракт: [CURRENT-ORBIT](design/CURRENT-ORBIT.md).

## Проверенные рабочие сценарии

| Экран | Фактическая проверка | Результат |
|---|---|---|
| Desktop production UI | CURRENT 1440/1024/768; ORBIT 390, настоящий drawer/rail; создание заметок, фото и метки, импорт/воспроизведение записей, безопасный HTML/документ, веб-закладка, Study FSRS, черновик/активность, backup SQLite, JSON/SVG export | **PASS**, tsc/Vite и реальный Python IPC/SQLite, без JS ошибок, только синтетические материалы. |
| Native DSH | Official DSH 0.4.0-rc.2, установленные ASTRID tarballs, native workspace/session/composer и русская локализация, CURRENT 1440 и ORBIT 390, реальные Settings/Plugins/Memory/Study/Overview/Calendar/Workspace/PenLab | **PASS**, 1440/1024/768/390 scrollWidth=viewport, 0 JS/console errors. Native чаты и история не подменены. |
| Календарь | Месяц/неделя/день, CRUD событий и задач, выполнение, часовые пояса, конфликт revision, защищённый импорт, ICS, reload, компактный 390px. Actual official DSH rail → HTTP → SQLite | **PASS**, 39 RPC и 18 actual DSH HTTP ответов, полный Desktop GUI smoke. Без декоративных полос на событиях. |
| Memory OS | Обзор, хронология, библиотека, конкретная запись/редактор, поиск, входящие; 1440 и 390. Реальные записи create/edit/search/delete, новый DSH process и browser reload, SQLite независимое чтение | **PASS**, 8 fixture-строк (включая удалённые), `integrity_check OK`, 0 JS/console errors. Найдены и исправлены контраст snapshot, слипшиеся число/подпись, лишние английские заголовки и необоснованная формулировка про изучение. Русские «Сводка дня», «Записи дня», «Темы в записях» основаны на фактической структуре. |
| Pen Lab | Новый scoped shadow-root стиль, 5 видимых навигационных сегментов 390px; бланки, print intent, JPG capture/markers, 3 cells, редактирование штрихов/undo/порты, profile persistence, JSON/SVG/scene export, пагинация и missing-glyph guard | **24/24 unit + реальный Chromium workflow PASS**, физический плоттер/принтер не отправлялись. |
| Workspace / Office / Audio | Реальные Docs, Sheets, Slides, Web note, Media; CURRENT chrome и ORBIT compact tabs, содержание редактора не менялось | **PASS** portable browser/Office/Media regression, 12/12 real viewport checks 1440/390, 0 overflow/JS errors. DOCX/XLSX/PPTX экспорт проверен по ZIP/XML, WAV сохранение→перезапуск→воспроизведение/побайтовый download. [Подробности](CURRENT-ORBIT-WORKSPACE-QA.md). |
| Desktop control wiring | Консервативный статический JSX AST аудит | 341 JSX control, 212 кнопок, 12 корректных form submits, 0 потенциальных orphan handlers. Не выдаётся за нажатие каждой внешней SDK кнопки. |
| Python core | Pinned requirements, изолированные SQLite | **52/52** headless tests PASS. Два старых Tk-window tests намеренно исключены по отсутствию DISPLAY; не новая ошибка selected-дизайна. |

## Настоящий активный ИИ-чат

В отдельном временном профиле настроен штатный официальный DSH provider на
loopback SSE endpoint, явно названный **«Локальная QA-модель (fixture)»**. Это
детерминированный синтетический ответ, не вывод настоящей модели. DSH реально
создал native workspace/session, отправил пользовательский тестовый запрос и
получил два HTTP SSE запроса (main + title). Проверены user bubble, live elapsed/Stop,
поток Markdown, завершённый ответ, mobile 390px, 0 JS/console errors. Никакие
tool calls не имитировались.

На запрос владельца scoped UI label `Глубокое погружение` заменён на
`Астрид обдумывает · …` с сохранением настоящей reasoning/streaming семантики,
длительности и `aria-live`. Синий статус приведён к монохромному белому. Никаких
изменений vendor/model prompt или личных данных. Проверяемый сайт использовал
локальный детерминированный provider, не внешний LLM. Fixture config отсутствует
в production plugins. Воспроизводимый тест `integration/tests/current-orbit-chat-fixture.py`
создаёт новый temp DSH_HOME и исключает настоящие API credentials из subprocess.

## Визуальные доказательства

- Desktop CURRENT 1440 `libfile_1264b975b5508191acbf412c2a16a975`, ORBIT 390 `libfile_0d6c1e26e5f481918f31c324a212e852`, 1024 `libfile_960ba359a9188191b796880b9ef7945e`, 768 `libfile_ef9409676c64819181236107f8d19ca0`.
- Native DSH CURRENT `libfile_47ab5a9d7c488191838b1cddae140976`, ORBIT 390 `libfile_7913842fcf8c81918eda86c0634ae087`, drawer `libfile_7d3bb6c0a5d48191831cb9ed869424de`.
- Active chat fixture streaming `libfile_cc1a0e1c9e2c8191a3313424389ce2b6`, final `libfile_37a88d8102708191b13905c43715e16d`, mobile `libfile_f6dbafeb6a188191b8ae530dc3e3d631`.
- Calendar real DSH `libfile_2d15f3de42548191a3cc663d2eeeec2a`, Desktop `libfile_944c54dc21488191a256834c0e776f07`, mobile `libfile_35b6eedbf8288191989367a71057b18f`.
- Memory overview `libfile_4072038a8a5c8191934999e6cebb0b38`, окончательная RU хронология `libfile_958304db12288191a0e319bb0873334d`, mobile `libfile_96b99d1306388191b3f5279ef3ad339a`, библиотека `libfile_6f1ad8087ec48191b95c217b98893e1f`.
- Pen Lab `libfile_8ecfdea7caf8819189a9dd184cd82f76` / `libfile_f404b7dc3cb88191b99d46bfeb8d45a5`, mobile `libfile_fdc52583e8508191a69e40bedcc2fb0e`.
- Workspace `libfile_3b45f907552c8191bf129e7973974fe5` / `libfile_870e30e77a908191b39e96938da12dfe`; все 12 реальных ракурсов в отдельном [Workspace QA](CURRENT-ORBIT-WORKSPACE-QA.md).

## Границы проверки

Windows Tauri/WebView2/native GenOffice Slides и реальное оборудование требуют
целевого Windows-компьютера. В Linux сохранён реально работающий базовый PPTX
редактор при недоступном native Slides. Внешний браузерный провайдер и учётные
записи не заявлены как работающие. Физические микрофоны, TinyASR/WASAPI, телефон,
плоттер/принтер и платные LLM не запускались. Позитивный переход Workspace→новый
native chat требует отдельной приёмки, локальные документы и agent Office actions
подтверждены. Не делать вывод о качестве LLM по детерминированному QA fixture.

## Повторяемость

Понадобятся официальный DSH 0.4.0-rc.2, Python из `astrid/requirements.lock`,
Playwright и Chromium, `npm ci` в `astrid/apps/desktop`. Тесты:
`integration/tests/frid-ui-route-audit.py`, `frid-installed-upgrade.py`,
`current-orbit-chat-fixture.py`, `frid-desktop-control-audit.cjs`,
`astrid/apps/desktop/tests/frid_workspaces_smoke.py`, тесты отдельных плагинов.
Свежий тестовый профиль всегда отдельный от пользовательской DSH базы.

## Финальный независимый прогон на точных исходниках

После последней поправки Memory хронологии и patch bump повторён общий проверочный
прогон с нуля, на настоящем официальном DSH:

- **46/46 JS tests**, 0 failures / 0 skips: native DSH registry, Python/SQLite агент,
  Office, Pen Lab, календарный backend, синхронизация, очереди/отмена/transport, FFmpeg.
  **52/52** relevant headless Python core (два старых Tk-window tests отдельно требуют DISPLAY).
- **17 UI состояний, 638 видимых экземпляров button/link, 267 уникальных подписей, 0 без имени,
  15 корректно disabled, 0 horizontal overflow, 0 JS/console errors**. Учитываются open shadow roots,
  actual route markers, native Automation create/cancel без сохранения, Settings, Plugins, launcher,
  возврат в composer/reload, открытие настоящей rail 390px. Это инвентаризация/ключевые действия,
  а не заявление о нажатии каждой внешней SDK кнопки.
- Fresh-profile `current-orbit-chat-fixture.py` повторно **PASS**, real loopback SSE,
  живой статус «Астрид обдумывает», aria, elapsed/Stop, complete Markdown, mobile 390px.
- Реальный штатный DSH package upgrade от уже опубликованного safe FRID: 7 установленных,
  5 действительно изменённых patch-версий. **51 существующая SQLite таблица полностью
  эквивалентна по строкам**, schema `user_version=11` unchanged, integrity OK, без дублирования.
  Сохранены ранее созданные событие, задача, заметка, документ и оценка. Контракты и ID неизменны.

| Пакет | Safe FRID | CURRENT / ORBIT |
|---|---|---|
| dsh-astrid | 0.3.2 | 0.3.3 |
| dsh-astrid-memory | 0.1.2 | 0.1.3 |
| dsh-astrid-organizer | 0.1.2 | 0.1.3 |
| dsh-astrid-workspace | 0.1.1 | 0.1.2 |
| dsh-astrid-penlab | 1.0.2 | 1.0.3 |
| dsh-astrid-overview | 0.1.1 | 0.1.1 (общий shell style) |
| dsh-astrid-study | 0.1.1 | 0.1.1 (общий shell style) |

Точная дельта подготавливается от опубликованного safe HEAD; неизменённые GenOffice/LFS
и основная ветка сохраняются. Архив является исходным обновлением, не Windows installer.
