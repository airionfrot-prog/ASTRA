param([switch]$Demo)
. "$PSScriptRoot/runtime.ps1"
if (!$Demo) { throw 'Only -Demo is supported' }
& $py -m apps.desktop.demo
exit $LASTEXITCODE
