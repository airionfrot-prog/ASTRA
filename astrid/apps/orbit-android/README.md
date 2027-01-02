# ORBIT для Android и Galaxy Watch 8

Два исходных модуля: `phone` (телефон/планшет, Android 9+), `wear` (Wear OS). Версия приложения 1.0-spec. Один applicationId и один подписант на обоих устройствах необходимы для Google Wearable Data Layer. Это не готовый проверенный APK.

## Сборка

Перед сборкой запустите из каталога `astrid`: `python scripts/doctor.py --target android --json`. Это чтение наличия JDK, SDK, platform 35, build tools и контрольной суммы Gradle Wrapper, без загрузки и без принятия лицензий. Даже найденный файл лицензии не является подтверждением согласия владельца.

JDK 17, Android SDK Platform 35, Build Tools 35.0.0, Google Maven, Gradle 8.10.2. Установите SDK по правилам своей организации; лицензии принимает владелец SDK. Обёртка проверяет SHA256 архива Gradle.

```sh
cd astrid/apps/orbit-android
./gradlew :phone:assembleDebug :wear:assembleDebug
# Windows: gradlew.bat :phone:assembleDebug :wear:assembleDebug
```

Установите APK `phone/build/outputs/apk/debug/phone-debug.apk` на телефон и `wear/build/outputs/apk/debug/wear-debug.apk` на часы. Для передачи через Google Play необходим собственный ключ; его не добавляют в репозиторий. На реальных устройствах проверьте запрет/отзыв RECORD_AUDIO и разрешение уведомлений Android 13+, экран блокировки и принятие команды с часов.

## Что действительно делает программа

- «Устройство»: выбор реальных входных AudioDeviceInfo, уровни микрофона, пауза, продолжение, таймер. MediaRecorder пишет AAC в контейнер M4A в приватный каталог с foreground-уведомлением. Входы ОС могут не поддержать предпочтительный маршрут. Если выбранный микрофон исчезает, запись останавливается с предупреждением; автоматической подмены входа нет.
- «История»: реальные файлы и SQLite-записи, исходные отметки времени, фото через системный диалог, экспорт оригинала через SAF. «Память»: заметки и история; «Органайзер»: задачи, выбор времени локального напоминания, отмена при выполнении и восстановление после перезагрузки, явный переход в стандартную форму создания события. Напоминания приблизительные, зависят от Doze и разрешения ОС. «ASTRID»: оригинальный Pixel Mini, быстрый текст и переход по вручную установленному HTTPS-адресу.
- Для ближайшего занятия владелец отдельно разрешает READ_CALENDAR, выбирает один видимый календарь, может отозвать выбор. В ответ на запрос сопряжённых часов передаются только название/время ближайшего открытого события в следующие 14 дней; private/confidential пропускаются. Часы: пользователь разрешает управление в приложении телефона. Без флага приложение не раскрывает состояние и данные даже сопряжённым часам. Сообщения start/stop/mark/status/note/plan подтверждаются телефоном. Если нельзя начать захват в фоне, приложение просит открыть телефон, а не утверждает, что запись уже идёт. Отсутствие Google Play Services и первого сопряжения проверять на устройствах. Диктовка Android зависит от системного провайдера.
- Pin: включите обработку совместимых медиакнопок с открытым приложением. Одно нажатие — запись/остановка, двойное — отметка, длинное — системный ввод речи с подтверждением. Не обещает поддержку произвольной Bluetooth-петлички или чтение неизвестного протокола заряда.
- Wake-on-LAN: только подтверждённое нажатие и частный/локальный адрес. Сообщение «отправлен пакет» не означает, что удалённый ПК включился. Нет доступа друг к другу, пока владелец не включил канал.

## Синхронизация без облачного аккаунта

Не экспортируйте локальный DSH IPC/SQLite/worker в интернет. В комплекте узкий входной HTTPS-сервис для владельца: выбранная завершённая аудиозапись с её фото и отметками → ASTRID на ПК; в обратную сторону разрешён лишь файл, который владелец заранее выбрал в командной строке. Никаких операций «отправить в Telegram» или произвольного выполнения кода у этого сервиса нет.

1. В домашней сети или своей overlay-сети подготовьте явный приватный IPv4-адрес, DNS-имя и соответствующий ему TLS-сертификат, которому доверяет ОС телефона. Не отключайте проверку сертификатов. Не настраивайте переадресацию порта в публичный интернет.
2. Запустите из каталога `astrid` с установленным core и его штатными зависимостями:
   ```sh
   # Адрес, профиль и пути замените своими
   python -m integration.orbit_relay --profile /my/astrid/profile --bind 192.168.1.12 --port 9448 --cert /my/https/fullchain.pem --key /my/https/key.pem
   # Передать телефону конкретный файл: добавьте --share /my/material.pdf
   ```
   В интерактивном терминале появится секрет сопряжения на 20 минут. При каждом запуске он новый; не помещайте его в чат или URL. Ctrl+C отключает приёмник. По умолчанию bind только loopback; принимать на приватном интерфейсе требуется явно.
3. «История» → «На мой ПК: название записи» → введите HTTPS-адрес и код → «Передать». Клиент сообщает об успехе только получив квитанцию с длиной и SHA-256 исходника и количеством отметок. При ошибке исходник на телефоне сохраняется; повторная передача того же сеанса не размножает объекты.
4. «ASTRID» → «Получить выбранный файл с ПК» получает только заранее опубликованный через `--share` файл и открывает системное «Сохранить». Код хранится в оперативной памяти только до конца операции.
5. После переноса на ПК как обычно доступны поиск и проверяемые инструменты STT/OCR. Внешний провайдер и автоматическая публикация не включаются. Максимум за сеанс: 256 МиБ; один файл до 128 МиБ; проверка фотографий в ядре строже.

## Проверки и границы

`tests/PinMathTest.java`: числовой разбор адреса/MAC, 102 байта magic packet, жесты кнопки; пакет в сеть в тесте не отправляется. `astrid/integration/test_orbit_relay.py`: TLS с временным тестовым сертификатом и строгой проверкой доверия, original WAV/PNG → SQLite → побайтный roundtrip, отметка 1 с, отказ неверному/истёкшему коду и браузерному Origin, повтор того же запроса, один явно выбранный файл обратно. Ни эти тесты, ни responsive web-снимок не являются испытанием смартфона, настоящей петлички, WOL или часов. Во время текущей Linux-приёмки лицензия SDK не была принята владельцем, поэтому файла APK, положительного сообщения о сборке и физической проверки нет.

Pixel Mini: статические PNG `shared/src/main/res/drawable-nodpi/pixel_*.png` генерируются из исходных `harness-plugins/dsh-astrid/lib/mascot/pixel-mini-*.svg` посредством Inkscape `--export-width=130`. Ни один пользовательский SVG не изменён. `MascotStateTest.java` проверяет семь именованных состояний без SDK; после лицензионной настройки SDK требуется весь Android/Wear аппаратный тест по существующему списку. Watch отображает фактически подтверждённую запись с ограниченным сроком актуальности, а не выдуманный статус микрофона.

### Offline drill / OmniChat (third iteration)
The owner exports a selected source-bound question deck from Study (JSON schema astrid-drill-v1). Import only through Android's document picker. SQLite migration 1→2 adds non-destructive drill tables; no existing recording tables removed. Watch stores up to eight explicitly granted cards offline and optionally submits review receipts through the paired phone. Revoke on phone and delete old cached deck locally on watch if desired. Android notification categories are event-based; no network push is claimed.
Start relay on the PC with the existing TLS arguments plus --conversation OWNER_SELECTED_UUID --voice-only. Verify the exact title/id on phone before connecting. The bearer stays only in memory. Android voice requires installed on-device SpeechRecognizer (API31+) or manual text. The Wear system recognizer may use network; the user sees the warning and reviews the transcript before sending. The watch only receives the phone's currently separately approved session, never the relay token. Check typed/voice turns, invalid token, revoked sharing, stale ID, duplicate retry, no active microphone and offline deck sync on actual authorized devices after SDK acceptance.
