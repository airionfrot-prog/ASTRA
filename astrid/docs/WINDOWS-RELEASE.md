# Windows release: проверяемая офлайн-поставка, не готовый подписанный установщик

В текущем облачном Linux не собирались и не запускались Windows Tauri `.exe`, сторонний компилятор installer и реальное устройство. Механизм ниже подготавливает полноценный **source-derived** per-user пакет на согласованном Windows x64 builder. Никаких загрузок SDK/весов, установки на компьютер владельца, изменения прежнего профиля, принятия лицензий, подписания чужим сертификатом или запуска installer автоматически. Потребуются официальные доверенные инструменты и самостоятельное решение владельца об условиях лицензий.

## Воспроизводимые входы

1. Чистый git checkout конкретного commit. `astrid/scripts/doctor.py --target desktop --strict`, Python 3.12 x64, MSVC/Rust, Node соответствующей версии, `npm ci` по существующему package-lock; Cargo.lock фиксирует Rust deps. Использовать заранее подготовленные trusted caches/локальный registry. Для создания native executable: из `astrid/apps/desktop` `npm run build`, затем `cargo build --locked --offline --release --manifest-path src-tauri/Cargo.toml` после подготовки npm/Rust caches (Windows MSVC builder). Не отключать проверку зависимостей ради прохождения сборки. Если нет офлайн cache, это недоступная среда, а не повод молча устанавливать.
2. Оператор получает официальный [Windows embedded Python](https://docs.python.org/3.12/using/windows.html#the-embeddable-package) 3.12.x x64 под разрешённой лицензией; записывает **проверенный извне** SHA256 точного ZIP. Embedded version указывается в manifest и сверяется реальным выполнением staged interpreter. Builder Python/pip использует только wheelhouse, а embedded runtime не превращается в универсальный pip-инсталлятор.
3. Подготовить complete reviewed wheelhouse Windows x64/Python3.12, только wheel, включая transitive зависимости `requirements.lock` + editable Office `requirements-office.txt`. Каждая точная версия и SHA256, без direct URL/source distributions, непроверенных `.pth`, setup.py/LFS executable placeholders. Сборочный скрипт проверяет manifest, wheel metadata, target ABI, активные зависимости, pinned direct requirements, и vendor устанавливается офлайн `--require-hashes --no-index --no-deps --only-binary=:all:`. Никаких автоматических моделей/OCR/FFmpeg/TDLib/browser или внешних аккаунтов в этом комплекте; они описываются готовностью и отдельными разрешёнными опциями.
4. Выберите доверенный официальный Inno Setup compiler `ISCC.exe` с заранее проверенным SHA-256; установку компилятора/лицензию выполняет владелец, скрипт этого не делает. [PrivilegesRequired](https://jrsoftware.org/inno-setup/documentation/topic_setup_privilegesrequired.htm), [AppId](https://jrsoftware.org/inno-setup/documentation/topic_setup_appid.htm). Пакет ниже не подписан и не выполняет WebView2 bootstrap; при отсутствующем [WebView2](https://learn.microsoft.com/microsoft-edge/webview2/concepts/distribution#detect-if-a-webview2-runtime-is-already-installed) владелец устанавливает официальный runtime самостоятельно.

`reviewed-inputs.json` рядом с выбранными артефактами (пример структуры, **без выдуманных хэшей**):

```json
{
  "schema":"astrid-reviewed-release-inputs-v1",
  "version":"0.1.0",
  "sourceCommit":"<40 hex exact Git SHA>",
  "pythonVersion":"3.12.x",
  "python":{"file":"python-3.12.x-embed-amd64.zip","sha256":"<reviewed SHA-256>"},
  "exe":{"file":"astrid.exe","sha256":"<reviewed SHA-256>"},
  "wheels":[{"file":"wheelhouse/package-exact-version.whl","sha256":"<reviewed SHA-256>"}]
}
```

Заполнить все реальные строки wheelhouse. Hash receipt не утверждает publisher authenticity; сведения о происхождении и license остаются у оператора. Для команд не использовать данные автора или путь к чужим установкам. Скрипт отказывает Linux stage/installer, неправильному/изменённому исходному commit, ZIP traversal/коллизиям Windows имён, неразрешимым wheel deps, несовпадению хэшей и существующей папке output.

## Сборка

Из `astrid/` на Windows **с отдельными пустыми output directories**:

```powershell
python scripts/release/release.py stage --inputs C:\approved\astrid-inputs --output C:\build\ASTRID-stage --confirm-stage
# Из результата взять manifestSha256, сверить его с отдельным сохранённым record.
python scripts/release/release.py verify --payload C:\build\ASTRID-stage --manifest-sha256 <manifestSha256>
python scripts/release/release.py zip --payload C:\build\ASTRID-stage --manifest-sha256 <manifestSha256> --output C:\build\ASTRID-portable.zip
python scripts/release/release.py installer --payload C:\build\ASTRID-stage --manifest-sha256 <manifestSha256> --output C:\build\ASTRID-installer --compiler C:\trusted\ISCC.exe --compiler-sha256 <ReviewedCompilerSHA> --confirm-compile
```

Staging создаёт `ASTRID.exe`, vendored `runtime/python.exe` и `app/core`, `ASTRID_RELEASE.json` с полным byte manifest. Python получает только exact embedded paths (без авторского cache или PATH runtime) и выполняет импорты Office, FTS5 и реальный JSONL `day` на **новом временном** профиле. Детерминированный portable ZIP из тех же staged байтов с сортировкой и фиксированным timestamp; output manifest проверяет каждый файл и лишние файлы/коллизии. Нативная бинарная сборка/installer может зависеть от toolchain metadata и подписей; **не обещается побайтная воспроизводимость EXE между произвольными Windows компьютерами**. Внешний manifest SHA хранится отдельно и сверяется доверенным инструментом; неподписанный ZIP/EXE не даёт криптографической идентификации издателя.

Installer предлагает изменить каталог (по умолчанию per-user `LocalAppData/Programs/ASTRID/releases/version-manifestDigest12`) и выбрать ярлык на рабочем столе (по умолчанию включён). Выбранная папка используется точно, включая пробелы, без автоматического дописывания имени. Нужна отдельная новая/пустая папка; существующая допускается только при точном SHA манифеста этой же версии. Повтор установки той же версии помнит каталог и выбор ярлыка; для переноса сначала удалите именно эту установку. Разные релизы имеют отдельные AppId и ярлыки Start Menu/Desktop, поэтому удаление одного не трогает другой. Нет автозапуска, произвольных registry-изменений или очистки старых версий/данных. Native Windows CI проверяет оба выбора ярлыка, его target/Start In/icon, пути с пробелами, переустановку, запрет непустого постороннего каталога и удаление; это не подтверждает интерактивную работу мастера на компьютере владельца. Новый native release по умолчанию использует **отдельный новый** профиль `LocalAppData/ASTRID/profiles/version-commit12`, без переноса чужих/старых данных. Для сознательного перехода выберите restore в новый sibling profile, сверив источник, SHA и план, затем запустите с `ASTRID_DATA_DIR` именно этого профиля. Старый release/profile не изменяется. Rollback — запустите предыдущий versioned shortcut со старым неизменённым профилем; не открывайте upgraded SQLite в старой версии. Удаление versioned installer удаляет только его комплект, не пользовательскую SQLite/WebView. Профиль выбирается явно для каждого DSH запуска (нет скрытого desktop default). Авто-update/скачивание/подпись не реализуются этим скриптом, owner вручную выбирает новую проверенную поставку.

Проверка Linux (`python -m unittest tests.test_release_packaging -v` из `astrid/`) использует исключительно синтетические файлы с надписью fixture, проверяет стабильный ZIP, SHA mismatch, path traversal/Windows aliases, отказ неподтверждённым wheel и отсутствие installer auto-run/profile deletion. Успех unit ≠ Windows installer. До реального релиза обязательны staged Windows imports, native запуск чистого профиля, второй профиль/restore/rollback, WebView2 и OS vault, DPI/микрофон; проверить установку и удаление в тестовой VM, затем отдельная подпись и проверка владельцем.

Скрипт подготовки проверяет точные версии builder-зависимостей из `scripts/release/requirements-builder.txt` (pip 26.3, packaging 26.4). Установите их в отдельную проверенную Python 3.12 среду сборщика из предварительно одобренных офлайн wheel; сборщик не загружает их самостоятельно.

## Проверяемая CI тестовая поставка

Ветка draft `astra/astrid-calendar-penlab-20270101` имеет отдельный Windows x64 workflow `windows-test-installer.yml` для публичного репозитория. Только стандартный бесплатный Windows runner, read-only checkout exact SHA, без secrets, без merge/main, без автопубликации release. CI **собирает актуальный CPython 3.12.16 из официальных source (PSF, опубликованный SHA)**: 3.12.10 оставался последним официальным бинарным 3.12 и служит только bootstrap builder, не shipped runtime. Официальный PC/layout формирует embedded ZIP. Используется стандартный windows-2022 (MSVC v143 задан явно): исходный PCbuild 3.12 не распознаёт Visual Studio 18 (в первом CI запуске выбирал отсутствующий v140, MSB8020). Wheels скачаны только из PyPI binary distribution, сверены с SHA точных официальных release entries, сохраняется wheel manifest; npm/Cargo используют lock. Inno 6 берётся из штатного Windows runner с Authenticode либо из проверенного официального 6.7.3 asset только внутри disposable CI. Installer/portable формируются одним exact payload. CI ставит EXE в новый временный путь, сверяет каждый файл установленного payload, запускает реальный bundled Python/core в чистом профиле и проверяет старт Windows процесса. Это не интерактивная GUI-приёмка и не подпись издателя. Только при successful run доступны actual installer/portable, SHA256SUMS, reviewed inputs, exact manifest и QA report; срок artifact 7 дней. Наличие workflow не означает, что он уже успешно выполнился.
