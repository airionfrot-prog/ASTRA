$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot/..
$py = if ($env:ASTRID_PYTHON) { $env:ASTRID_PYTHON } else { 'python' }
