param([ValidateSet("status","backup")][string]$Action="status")
$ErrorActionPreference="Stop"
$python=Join-Path $HOME ".cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
Push-Location (Join-Path $HOME "Desktop/ASTRID")
try {
 $request=ConvertTo-Json -Compress -InputObject @{op=$Action}
 $result=$request | & $python -E -s -m core.api.bridge | ConvertFrom-Json
 if(!$result.ok){throw "Database operation failed: $($result.error)"}
 if($Action -eq "backup"){Join-Path "$HOME/.dsh/profiles/desktop/astrid-data" $result.value}
 else {$result.value|ConvertTo-Json -Depth 4}
} finally {Pop-Location}
