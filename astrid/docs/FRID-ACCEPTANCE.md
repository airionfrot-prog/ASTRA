# ASTRID · FRID — состояние приёмки

## Объём и происхождение

Изменения внедрены в действующую оболочку DSH и Desktop, а не в отдельный демонстрационный сайт.
Исходники для работы восстановлены из точного head черновика PR #1:
`1579736c1846900177675a9bc48fe73a1c228bc3` (base `429f025a918e7186abb62b8dd8a90afb3e09caad`).
Проверены 312/312 Git blob-хэшей файлов корня, `astrid`, `harness-plugins`, `integration` и
`harness-distribution`. Полное дерево GenOffice и payload Windows-сборки из LFS не загружались,
не изменялись. В репозитории сохраняются их прежние версии. Проверка проводилась с новым
временным профилем, тестовыми документами и отдельной SQLite; пользовательские данные и
ключи не использованы. Основная ветка не сливается.

## Матрица функций и кнопок

| Экран / сценарий | Реализация и проверенное действие | Статус и ограничение |
|---|---|---|
| DSH: главная, rail, история чатов | Реальный DSH 0.4.0-rc.2 с точным авторским Pixel Mini (18 SVG), узкая rail в общей рамке и отдельные native чаты. Белая +, сворачивание/возврат, поиск/фильтр/workspace, native Add workspace, Edit path, New Session, локальный черновик, белая отправка. Три декоративные CTA-плашки удалены; переходы Overview/Study сохраняют настоящую навигацию. RU locale штатный. | **Реальный host/UI подтверждён.** Онлайн-LLM не вызывался; локальный черновик не отправлялся. |
| Desktop: главная и подразделы | Production Vite build, настоящий Python SQLite IPC, 14 screen captures; единый FRID. Создание/повторное открытие заметки, WAV/PNG import, тайм-коды/download, метки фото, безопасный HTML, тестовый микрофон, веб-закладка, импорт словаря, FSRS, поручение/очередь, backup, JSON export, plotter SVG, 390px. | **Реальные React-компоненты + core подтверждены.** Windows Tauri/WebView2 и native OS dialogs не проверены. |
| Settings/Plugins | Штатное открытие и навигация DSH; семь собственных пакетов реально активированы. Desktop настройки и существующие средства управления. | **Реальная оболочка подтверждена.** Все внешние/платные провайдеры и каждая настройка конкретного Windows профиля отдельно требуют приёмки. |
| Календарь (Desktop/DSH) | Общий месяц/неделя/день, диапазон, выбранная дата, IANA-пояс, поиск/фильтр, событие создать/открыть/редактировать/удалить, задачи создать/изменить/выполнить/удалить, reload, выбор даты. Native DSH rail → реальные HTTP → SQLite; независимая проверка состояния БД. | **9 Python unit + 39 RPC и отдельные реальные E2E Desktop и native DSH PASS.** Тёмный DSH проверен; системная светлая тема может сохранять светлую native rail. |
| Календарь — импорт/экспорт/серии | Protected import, ICS, DST, конфликт ревизии, учебная серия preview/commit, snapshot preview/cancel и legacy agenda. | **Реальные SQLite RPC и Desktop E2E PASS.** См. [CALENDAR-REAL-QA](CALENDAR-REAL-QA.md). |
| Memory, архив, Overview | Создание, редактирование, поиск из Overview, restart DSH и браузера, удаление; статус active/deleted и integrity_check проверены напрямую в SQLite. Устойчивый локальный fallback с явным сообщением о недоступном backend. | **Real E2E PASS.** Проверен отдельный чистый профиль, не пользовательская история. |
| Study, словарь, оценки | Новый термин и оценка 4 записаны через реальный DSH UI; повторный запуск подтверждает сохранность UI и SQLite. Desktop Study search. | **Real E2E PASS.** Дополнительно unit tests словаря, FSRS, предметов и academic tools. |
| Сохранение и конкурентность | Неизвестный результат сохраняет локальный черновик и uncertain marker после reload; read-only сверка, без автоматического повтора записи. Durable SQLite receipt tool-call: повтор с теми же аргументами возвращает прежний результат, с другими аргументами конфликт, pending после сбоя явно неизвестен. Защитные revision и детерминированный UUID календаря сохранены. | **8 SQLite reliability + 2 native registry tests + JS sync/transport tests PASS.** Не распространяется магически на каждый сторонний API. |
| Агент: инструменты, параметры, ошибки | 27 astrid-инструментов и 3 PenLab через официальный DSH registry. Схемы проверяются в host перед Python. Исправлена навигация/draft на реальные SDK панели и `uiWorkspace.startSession`. Действия office, память, учёба, события, задачи выполнены через официальную сборку system prompt/tools и реальный bridge. | **Real native DSH registry + Python/SQLite PASS.** Оплачиваемый внешний модельный ответ не вызывался. |
| Лекция/аудио/конспект | Потоковые чанки упорядочены, аномальные объёмы отсечены, AbortSignal освобождает HTTP-слот при зависшем поставщике. Синтетический WAV→пики FFmpeg; Desktop импорт/download/тайм-коды. | **Transport/stream/FFmpeg и Desktop file UI PASS.** Физический микрофон, WASAPI, TinyASR, внешнее STT не проверены. |
| Pen Lab: Обзор, бланки, скан, штрихи, конспект | A4 формы, загрузка JPG, 4 маркера, выделение ячеек, редактирование/разрез/направление/порты/undo, отдельные метки, preview, persist/load, JSON/legacy/ductus, SVG & scene export, ошибки недостающих букв; native DSH panel. | **24 unit + official Cordis Host + Chromium 1366/390px PASS.** Только preview/export; физическая отправка отключена. |
| Workspace / Docs, Sheets, Slides | Настоящий Workspace bundle, исправлен старый хрупкий nativeDock на штатный mount main; реальный Workspace открывается. Official registry → SQLite: Docs create/read/verified replace/stale revision/delete/restore; Slides create/read/slide_write; Sheets create/read/cell_write. Installed UI: реальные Docs/Sheets/Slides create/edit и экспорт DOCX/XLSX/PPTX с проверкой ZIP/XML, русский текст, SUM(B1:B2)=5. | **Real Office agent, portable installed Workspace browser regression и экспорт PASS.** Positive Workspace-to-chat handoff не подтверждён: локальный документ и сообщение о необходимости папки сохранены/проверены, native агентские инструменты отдельно работают. Native Slides в Linux недоступен (422), честно предлагает проверенный базовый PPTX редактор. Windows GenOffice native/runtime отдельно не проверен. |
| Браузер | Shell открывает реальные зарегистрированные панели; Workspace веб-заметка + открытие HTTP(S) URL во внешнем браузере, Desktop локальная веб-закладка. Не заявляется встроенный полноценный upstream browser provider без его runtime. | **Локальный сценарий подтверждён.** Внешний браузер/учётные данные не проверялись. |
| Внешние плагины / телефон / Windows | Все исходные пути и конфигурации сохранены; не добавлены самостоятельные KG или медатлас. | **Не подтверждено:** совместная установленная Windows-сборка, оборудование, сторонние плагины конкретного профиля, мобильный клиент. |

## Что реально исправлено и измерено

- Очередь: отмена ожидающего вызова с 40-мс сигналом занимала **617 мс** при занятом worker,
  теперь **41 мс** на том же воспроизводимом сценарии. Ограничение ожидания 32.
- Если запись отправлена в bridge, отказ клиента ждать не убивает её посреди транзакции.
  При неизвестном результате выдаётся `mutation_status_unknown`; повтор требует read-only
  проверки. Идентичный tool-call ID повторно не мутирует состояние даже после reopen SQLite.
- В реальном DSH выявили, что model-facing JSON-schema не гарантирует runtime тип `revision`.
  Локальный host теперь валидирует required, additionalProperties, integer, boolean, string,
  arrays/objects и enums. Невалидный payload не доходит до Python.
- Порядок streaming chunks восстанавливается по index; шесть подряд отменённых зависших
  synthetic streams не исчерпывают HTTP-слоты, последующий запрос работает.
- Контролируемый SQLite fixture 12 000 записей, одинаковая страница 26 записей: фильтрация stream/status
  до JSON decode, исключение ненужной сборки текста **37.108 → 0.182 мс** (медиана 12 запусков).
  Не выдаётся за общий прирост скорости приложения.
- Исправлены гонки повторных FSRS-оценок и двойного stop записи, старт при сохранении;
  MediaStream освобождается, ошибки ядра выводят полное detail, мобильные маршруты не обрезаются.
- Сохранён кэш неизменного preview Pen Lab; фиксированное seed, объединение совместимых
  штрихов и детерминированный layout. Общий FPS/Windows не заявляется.

## Дизайн, anti-slop, реальные экраны

Действующий стиль — FRID: белый акцент без цветовых украшений, graphite, тонкие внешние
рамки, слабый grayscale mesh, точный авторский Pixel Mini (18 оригинальных SVG + отдельный mic concept), выразительные функциональные иконки stroke 2, меньше декоративных иконок.
Финальная версия убирает три искусственных CTA с главной. Точное совпадение bytes всех SVG
проверено; idle→wink→idle по прямому клику подтверждено и не симулирует ответ агента. Нет боковых полос, точек
или «палочек» у событий календаря; непрерывная месячная сетка. Документы и схемы сохраняют
собственный контент/белый лист. Единый контракт в [design/ASTRID.md](design/ASTRID.md).
После живого Impeccable исправлены низкий контраст placeholder, мелкие метки, сдвиг skip-link,
лишние карточки, полосы и декоративные подписи. Итоговый targeted static scan 11 изменённых UI source targets — 0 findings; live DSH
календаря — 0 primary findings. Desktop live home — 1 намеренная вложенность composer,
assistant — 0 findings; hover/focus sampled по бюджету детектора. Осталась намеренная
структура composer внутри внешнего рабочего окна в соответствии с пользовательским референсом.
Детектор не заменяет визуальной проверки и функциональных тестов. FRID snapshots получены с
реального DSH и production React, а PenLab — с реального автономного редактора.

Внешний Impeccable 4.13.22 использовался только в предыдущей изолированной QA. После
публикационного review два каталога сторонних skills и их hook-тест исключены из
поставки; никакой встроенный hook или зависимость внешнего AI-инструмента не заявляется.
Исторические результаты визуальной диагностики сохранены в отчёте. Независимые тесты
ASTRID, real route inventory и ручная проверка не зависят от стороннего skill. См.
[FRID-IMPECCABLE.md](design/FRID-IMPECCABLE.md).

## Повторяемость и ограничения

- Исторический полный run: **47/47**, включая отдельный upstream hook-тест; этот сторонний hook-тест исключён из публикуемой ветки. Остальные проверки ASTRID, SQLite, DSH, PenLab, office, FFmpeg не зависят от него. Внешняя оплачиваемая модель не используется.
- Python full core: **52/54** passed; оставшиеся 2 legacy Tk tests требуют DISPLAY. В этой среде
  даже установленный dummy Xorg не смог открыть display socket; ошибка окружения, не вывод
  о корректности Windows UI. Функции современного Desktop вместо них проверены production Vite
  и прямым Python IPC. Tauri/Rust/Win32 native не собраны и не запускались.
- Native DSH 0.4.0-rc.2, семь установленных ASTRID пакетов, изолированная база. Реальные
  UI сценарии проверены Chromium с тестовыми данными, без пользовательских ключей.
- Независимый [route/button audit](FRID-ROUTE-AUDIT.md): **17 состояний, 638 видимых контролов, 267 уникальных подписей, 0 без имени, 0 overflow, 0 JS/console errors**, открытые shadow roots/iframe, 390px navigation. Desktop AST 212 кнопок: 0 без обработчика или onSubmit.
- Реальный [Workspace QA](FRID-WORKSPACE-QA.md): DOCX/XLSX/PPTX экспорт, base Slides fallback, WAV save/reopen/playback и byte-identical download; не заявлена нативная Windows интеграция.
- Real installed upgrade: **7/7 packages**, shell 0.3.2, memory/organizer 0.1.2, overview/study/workspace 0.1.1, penlab 1.0.2. Старые event/task/note/grade/document сохранены. **51 существующая SQLite таблица полностью эквивалентна по строкам**, schema user_version 11 без изменений, integrity_check OK, без дублирования. Идентификаторы пакетов/контракты сохранены.

Команды regression (отдельный core venv с requirements.lock):

```bash
cd astrid
python -m unittest discover -s tests -v    # legacy Tk требует DISPLAY
cd ..
ASTRID_DSH_NODE_MODULES=/path/to/official/node_modules \
PENLAB_DSH_NODE_MODULES=/path/to/official/node_modules \
ASTRID_TEST_PYTHON=/path/to/python \
node --test integration/tests/*.test.mjs \
  harness-plugins/dsh-astrid-penlab/tests/*.test.cjs \
  harness-plugins/dsh-astrid-organizer/tests/calendar.test.cjs \
  harness-plugins/dsh-astrid-memory/tests/*.test.cjs \
  harness-plugins/dsh-astrid-workspace/tests/office-host.test.mjs
python integration/tests/frid-installed-upgrade.py --base /path/to/previous-checkout --dsh /path/to/dsh --python /path/to/core/python --chromium /path/to/chromium
python integration/tests/frid-ui-route-audit.py --dsh /path/to/dsh --python /path/to/core/python --chromium /path/to/chromium --report /tmp/frid-route-audit.json
node integration/tests/frid-desktop-control-audit.cjs
cd astrid/apps/desktop
npm ci && npm run build
```

Оставшаяся обязательная приёмка на пользовательском Windows: конкретный LFS runtime,
Tauri/WebView2/GenOffice, нативные диалоги/файловые ассоциации, настоящий внешний LLM со
stream/cancel/retry, физический микрофон/STT, конкретные third-party plugins и внешний браузер.
Не подменять эти зависимости фиктивным UI или тестом транспортного mock.

## Повторная чистая приёмка перед публикацией

После исключения сторонних AI-skill каталогов, hook-теста и опциональных запусков
внешнего detector в наших тестах создана самостоятельная чистая копия. Реальные
runtime-исходники семи плагинов не менялись. В этой копии повторно выполнены:

- `npm ci --no-audit --no-fund && npm run build`: PASS, TypeScript/Vite, 114 модулей,
  JS 901.84 KB / 270.05 KB gzip; стандартное предупреждение о размере чанка, не ошибка.
- **46/46** JS: 0 failures, 0 skips; официальный DSH 0.4.0-rc.2, Native registry,
  ASTRID Python SQLite, Pen Lab, Office, календарь, синхронизация, FFmpeg.
- **52/52** headless Python core с pinned requirements. Два старых Tk-window теста
  (`test_window_restart`, `test_restart`) намеренно исключены по отсутствию DISPLAY;
  ранее оба завершились именно ошибкой окружения.
- В поставке нет внешних AI-skill каталогов, hook-теста или их activation. Исторический
  внешний визуальный QA описан отдельно; нельзя считать его встроенной функцией.

Финальный source update сохраняет весь остальной проект и не меняет основную ветку
или пользовательские данные. Новые концепции FRID+ проверяются отдельно и не входят
в этот проверенный релиз.
