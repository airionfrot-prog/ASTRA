# ASTRID

Приватный снимок проекта ASTRID для DeepSeek Harness.

- `astrid/` — приложение, ядро, дизайн, документация и тесты.
- `harness-plugins/` — установленные плагины ASTRID.
- `genoffice/` — исходники GenOffice и редактора Slides.
- `integration/` — код интеграции и локального моста.
- `harness-distribution/` — архив установленной Windows-сборки Harness. Большие файлы хранятся через Git LFS.

Установленный Harness включён как бинарная сборка. Его исходный код отдельно в установленном приложении не обнаружен. Перенос проекта на другой компьютер требует настройки путей и проверки.

Пользовательские базы, переписки, настройки входа и ключи в репозиторий не включаются.

## ASTRID — приложение

Рабочие исходники, а не Windows-сборка, находятся в `astrid/` и `harness-plugins/`. Обновление сохраняет технические имена пакетов, общий локальный календарь и существующие режимы. Начните с [сценариев продукта](astrid/docs/PRODUCT_JOURNEYS.md), [карты инструментов агента](astrid/docs/AGENT-INTERFACE.md) и [аудита плагинов](astrid/docs/plugin-audit.md).

В Windows после подготовки Python из `astrid/requirements.lock` и полного закрытия Harness: `powershell -File astrid/scripts/install-harness.ps1 -Profile desktop -Launch`. Скрипт работает с локальными пакетами, не перезаписывает пользовательскую SQLite и не удаляет рабочие плагины. Перед запуском нового пресета проверьте описание существующих профилей в инструкции. Для Linux/стандартного DSH используйте `dsh plugin --profile web add <tarball>` и отдельный профиль. Конкретный Windows runtime и внешние модели требуют проверки на целевом компьютере.

Встроенная лаборатория «Почерк»: `harness-plugins/dsh-astrid-penlab/studio.html` можно открыть автономно, либо использовать штатный раздел Harness. Она не отправляет команды плоттеру.

## CURRENT Desktop / ORBIT Mobile, функциональная приёмка и разработка

Действующий UI-контракт: [CURRENT / ORBIT](astrid/docs/design/ASTRID.md), [выбранная композиция](astrid/docs/design/CURRENT-ORBIT.md),
[независимая визуальная приёмка](astrid/docs/design/FRID-IMPECCABLE.md). Результаты реальной приёмки и
ограничения целевого Windows-оборудования: [FRID-ACCEPTANCE](astrid/docs/FRID-ACCEPTANCE.md).
Старый светлый UI kit сохранён для совместимости. Не переносите демонстрационные
данные в рабочий профиль.

Приёмка выбранного CURRENT/ORBIT: [CURRENT-ORBIT-ACCEPTANCE](astrid/docs/CURRENT-ORBIT-ACCEPTANCE.md).
