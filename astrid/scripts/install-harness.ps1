[CmdletBinding(SupportsShouldProcess=$true)]
param([ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')][string]$Profile='desktop',[switch]$Launch)
$ErrorActionPreference='Stop'
$Repo=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$Root=Join-Path $Repo 'astrid'
if (!(Get-Command dsh -ErrorAction SilentlyContinue)) { throw 'Установите официальный DeepSeek Harness и убедитесь, что команда dsh доступна.' }
if (!(Get-Command npm.cmd -ErrorAction SilentlyContinue)) { throw 'Установите Node.js с npm.' }
if (!$env:ASTRID_DATA_DIR -or $env:ASTRID_DATA_DIR -notmatch '^(?:[A-Za-z]:[\\/]|\\\\[^\\]+\\[^\\]+\\)') { throw 'Сперва явно задайте ASTRID_DATA_DIR абсолютным путём к выбранной базе для этого DSH-профиля. Старый профиль не выбирается автоматически.' }
$env:ASTRID_ROOT=$Root
$env:ASTRID_GENOFFICE_ROOT=Join-Path $Repo 'genoffice'
# Do not reset a profile, replace user databases, or hardcode the original author's paths.
$packageDir=Join-Path $Repo 'harness-plugins'
$PackageHome=if($env:LOCALAPPDATA){Join-Path $env:LOCALAPPDATA 'ASTRID\packages'}else{Join-Path $env:USERPROFILE '.astrid-packages'}
$BuildFolder=Join-Path $PackageHome ([Guid]::NewGuid().ToString('n'))
$names=@('dsh-astrid','dsh-astrid-memory','dsh-astrid-overview','dsh-astrid-organizer','dsh-astrid-study','dsh-astrid-workspace','dsh-astrid-penlab')
$archives=@()
if ($PSCmdlet.ShouldProcess("DSH profile '$Profile'",'Pack and install ASTRID workspace packages')) {
  New-Item -ItemType Directory -Force -Path $BuildFolder | Out-Null
  foreach($name in $names) {
    $package=Join-Path $packageDir $name
    if (!(Test-Path (Join-Path $package 'lib/client.js'))) { throw "Пакет $name неполон." }
    Push-Location $package
    try { $tgz=(npm.cmd pack --silent --pack-destination "$BuildFolder" | Select-Object -Last 1); if ($LASTEXITCODE -ne 0) {throw "Ошибка упаковки $name"};$archives+=Join-Path $BuildFolder $tgz }
    finally { Pop-Location }
  }
  # Preserve archives: profile dependencies reference these tarballs.
  & dsh plugin --profile $Profile add @archives
  if ($LASTEXITCODE -ne 0) { throw 'Установка плагинов не выполнена. Данные профиля не изменялись скриптом.' }
  Write-Host ('Локальные пакеты: '+$BuildFolder)
  Write-Host 'ASTRID_ROOT/ASTRID_GENOFFICE_ROOT заданы для этого процесса. Перед первым рабочим запуском проверьте Python и зависимости ядра.'
  $patch=Join-Path $Repo 'integration/database/astrid-mode.patch.yml'
  if($Launch) {
    # Existing custom profiles may already contain the ASTRID preset. In that case use the user's merged patch instead of duplicating its id.
    $current=(& dsh --profile $Profile --dump-config | Out-String)
    if($LASTEXITCODE -ne 0){throw 'Не удалось прочитать конфигурацию профиля.'}
    if($current -match '(?m)^\s*- id: preset-astrid\s*$'){
      Write-Host 'В профиле уже существует preset-astrid. Для обновления allowlist проверьте его текущий патч по integration/database/astrid-mode.patch.yml.'
      & dsh --profile $Profile
    }else{ & dsh --profile $Profile --patch $patch }
  }else{Write-Host "Для запуска: dsh --profile $Profile --patch '$patch' (если ID preset-astrid ещё отсутствует)."}
}
