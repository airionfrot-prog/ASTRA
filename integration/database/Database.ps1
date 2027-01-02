param(
 [ValidateSet("status","backup")][string]$Action="status",
 [string]$Profile=$env:ASTRID_DATA_DIR,
 [string]$Python=$env:ASTRID_PYTHON,
 [string]$CoreRoot=(Split-Path -Parent $PSScriptRoot)
)
$ErrorActionPreference="Stop"
if(!$Profile -or ![IO.Path]::IsPathRooted($Profile)){throw "Set -Profile to the exact absolute existing owner profile. Nothing is selected automatically."}
if(!(Test-Path -LiteralPath (Join-Path $Profile "calendar.sqlite") -PathType Leaf)){throw "Existing calendar.sqlite not found. Refusing to create or open another profile."}
if(!$Python -or ![IO.Path]::IsPathRooted($Python) -or !(Test-Path -LiteralPath $Python -PathType Leaf)){throw "Set -Python to the approved absolute Python executable."}
if(![IO.Path]::IsPathRooted($CoreRoot) -or !(Test-Path -LiteralPath (Join-Path $CoreRoot "core/api/bridge.py") -PathType Leaf)){throw "Set -CoreRoot to the installed or source ASTRID application root."}
$profilePath=(Resolve-Path -LiteralPath $Profile).Path
$old=$env:ASTRID_DATA_DIR
$env:ASTRID_DATA_DIR=$profilePath
Push-Location -LiteralPath $CoreRoot
try {
 $request=ConvertTo-Json -Compress -InputObject @{op=$Action}
 $result=$request | & $Python -E -s -m core.api.bridge | ConvertFrom-Json
 if($LASTEXITCODE -ne 0 -or !$result.ok){throw "Database operation failed: $($result.error)"}
 if($Action -eq "backup"){
  $name=[string]$result.value
  if([IO.Path]::GetFileName($name) -ne $name -or !$name){throw "Unrecognized backup receipt"}
  $dst=Join-Path $profilePath $name
  if(!(Test-Path -LiteralPath $dst -PathType Leaf)){throw "Backup file absent"}
  $dst
 } else {$result.value|ConvertTo-Json -Depth 4}
} finally {Pop-Location;$env:ASTRID_DATA_DIR=$old}
