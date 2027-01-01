param([ValidateSet('Offline','Contract')]$Suite='Offline')
. "$PSScriptRoot/runtime.ps1"
Write-Output 'SKIP Tauri and external integrations'
if ($Suite -eq 'Contract') { & $py -m unittest discover -s tests -p test_ipc.py -v } else { & $py -m unittest discover -s tests -v }
exit $LASTEXITCODE
