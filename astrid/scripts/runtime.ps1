$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot/..
$py = "$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
if (!(Test-Path $py)) { $py = 'python' }
