. "$PSScriptRoot/runtime.ps1"
$env:ASTRID_PYTHON = (Get-Command $py).Source
$env:WEBVIEW2_USER_DATA_FOLDER = (Join-Path $PSScriptRoot '..\.demo\webview2')
foreach ($tool in 'npm.cmd','cargo','rustc') {
    if (!(Get-Command $tool -ErrorAction SilentlyContinue)) { throw "Missing $tool" }
}
Set-Location apps/desktop
if (!(Test-Path node_modules)) { throw 'Install dependencies in apps/desktop with npm install first' }
& npm.cmd run desktop
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& ./src-tauri/target/release/astrid.exe
exit $LASTEXITCODE
