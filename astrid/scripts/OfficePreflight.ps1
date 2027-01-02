# Read-only owner preflight for optional embedded ONLYOFFICE. No installs,
# WSL changes, firewall modifications, credentials output or document upload.
$ErrorActionPreference='Stop'
$os=Get-CimInstance Win32_OperatingSystem
$wsl=Get-Command wsl.exe -ErrorAction SilentlyContinue
$health=$false;try { $health=(Invoke-RestMethod -Uri 'http://127.0.0.1:8083/healthcheck' -TimeoutSec 3 -MaximumRedirection 0) -eq $true } catch {}
$app=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$embedded=Join-Path (Split-Path $app -Parent) 'runtime/python.exe'
$signedStatus='not-configured-or-runtime-unavailable'
if(Test-Path $embedded){Push-Location $app;try{$reply=& $embedded -B -I -c "from core.application.office_web import catalog;import json;print(json.dumps(catalog()))";if($LASTEXITCODE -eq 0){$signedStatus=($reply|ConvertFrom-Json).status}}finally{Pop-Location}}
[pscustomobject]@{windowsVersion=$os.Version;windowsBuild=$os.BuildNumber;wslCommandPresent=[bool]$wsl;loopbackDocsHealth=$health;signedServiceStatus=$signedStatus;nativeDocsServerSupported=$os.ProductType -ne 1;mirroredNetworkAndCallbackVerified=$false;systemChanged=$false}|ConvertTo-Json
Write-Host 'Windows 10/11 client: official ONLYOFFICE Docs installer targets Windows Server. Prefer the built-in local browser GenOffice fallback. WSL2 requires an explicitly configured Linux Docs service and proven bidirectional loopback callback; NAT is not automatically supported.'
