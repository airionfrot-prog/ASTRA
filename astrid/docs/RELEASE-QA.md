# Приёмка ветки ASTRID — календарь, интеграция и надёжность

Целевая проверка: Linux, официальный DSH 0.4.0-rc.2, Cordis 4.3, Chromium, Python/SQLite. Изолированная база и синтетические записи, без ключа внешней модели, личных данных или физического оборудования. `main` исходного репозитория не изменяется.

| Проверка | Результат |
|---|---|
| Python backend: 35 прежних headless + 9 новых | 44/44; миграция v11, CRUD, revision, shared task store, сериализация событий, import preview, IANA/DST/повторный импорт. Два старых Tkinter UI-теста не запустились без DISPLAY. |
| Organizer JS и real Python bridge fixture | 9/9; 39 RPC, Chromium, 390 px, импорт/экспорт, конфликт другого клиента, DST fold. |
| DSH host | 7/7, в том числе реальный native model-facing инструмент с полным календарным CRUD через Python/SQLite; FFmpeg WAV→пики, отмена, корректная синхронизация вложений. |
| Pen Lab | 24/24 локальных + 1 genuine DSH Host-test; новый основной слот «Почерк» прошёл официальный веб-прогон, демоскан и сохранение буквы. |
| Standalone desktop | TypeScript/Vite production build успешен; Chromium с настоящим JSON-lines Python backend: CRUD и completion, 3 вида календаря, DST/таймзона, reload, старый preview/commit сериала занятий, импорт preview/cancel, узкая ширина. Windows/Tauri Rust не собирались. |
| Официальный DSH Web: установленные локальные пакеты | Чистый профиль, установлен штатным `dsh plugin … add`, настоящий SDK открыл 5 доступных main-панелей. Обзор/Память/Учёба/Органайзер/Почерк без JS ошибок; создано событие и проверено после reload. Не запускались крупный workspace bundle, конкретные Windows внешние плагины и LLM. |

## Воспроизведение

```sh
# В активированной среде Python с astrid/requirements.lock
cd astrid
python -m unittest discover -s tests -p test_calendar_api.py
# В корне
node --test integration/tests/plugin-regression.test.mjs
# ASTRID_DSH_NODE_MODULES указывает на node_modules официального установленного DSH 0.4.0-rc.2
node --test integration/tests/real-dsh-host.test.mjs
node --test harness-plugins/dsh-astrid-organizer/tests/calendar.test.cjs
node harness-plugins/dsh-astrid-organizer/sync-calendar.cjs --check
cd harness-plugins/dsh-astrid-penlab
npm test
# PENLAB_DSH_NODE_MODULES указывает на те же node_modules DSH
node --test tests/layout-host.test.cjs
```

Браузерные тесты включены в `astrid/apps/desktop/tests/gui_smoke.py`, `harness-plugins/dsh-astrid-organizer/tests/browser-calendar.py`. Сначала подготовьте зависимости, тестовую папку данных и Chromium; прочтите инструкции в тестовых файлах. Тесты не должны запускаться на активной пользовательской БД.

**Не подтверждено и не скрывается:** целевая Windows Desktop сборка/LFS, полная Office/сгенерированный Workspace UI, реальный microphone/WASAPI/TinyASR, все 9 внешних плагинов, онлайн-LLM, физический плоттер. Для дальнейших работ см. `PRODUCT_JOURNEYS.md`, `plugin-audit.md`. Нет заявлений о проценте ускорения полного приложения: исправления касаются наблюдавшихся узких мест и тестов конкретных функций, а не аппаратно-зависимого общего benchmark.


Дополнительно — восстановленная двухуровневая навигация. В настоящем DSH проверены 54px узкая rail, отдельная история чатов, переключение на native conversation, сворачивание и повторное раскрытие, ширина 650 px без горизонтального overflow, заголовок ASTRID. Сквозная проверка внешней модели и существующих личных сессий намеренно не проводилась. Воспроизводимый smoke: `integration/tests/rail-browser-smoke.py` (официальный DSH_BIN, Chromium, Python-зависимости проекта).

Дополнение по брендингу: в чистом официальном DSH профиле отображён исходный Pixel Mini вместо кита. Повторно проверены переключение Чаты↔Календарь, collapse/expand, ширина 650 и отсутствие браузерных ошибок. В тестовой папке создан новый пустой диалог; реальная строка New Session отображается в штатной колонке чатов, composer открылся без обращения к LLM. Пользовательские исторические переписки не читались.