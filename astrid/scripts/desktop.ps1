. "$PSScriptRoot/runtime.ps1"
$env:ASTRID_PYTHON = (Get-Command $py).Source
& $py scripts/doctor.py --target desktop --strict
if ($LASTEXITCODE) { exit $LASTEXITCODE }
foreach ($tool in 'npm.cmd','cargo','rustc') {
    if (!(Get-Command $tool -ErrorAction SilentlyContinue)) { throw "Missing $tool" }
}
Set-Location apps/desktop
if (!(Test-Path node_modules)) { throw 'Install dependencies in apps/desktop with npm install first' }
& npm.cmd run desktop
if ($LASTEXITCODE) { exit $LASTEXITCODE }
Set-Location $PSScriptRoot/..
& ./Start-ASTRID.cmd
exit $LASTEXITCODE
