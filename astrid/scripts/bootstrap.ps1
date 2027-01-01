param([ValidateSet('Local')]$Profile='Local')
. "$PSScriptRoot/runtime.ps1"
Write-Output 'Demo only. Download: 0 bytes. Requires Python 3.12 with Tk and requirements.lock installed.'
& $py -c "import sys,tkinter;sys.path.insert(0,'.deps');from importlib.metadata import version;assert sys.version_info[:2]==(3,12) and all(version(k)==v for k,v in (line.split('==') for line in open('requirements.lock').read().splitlines()));from core.application.ical import ZONE;print(ZONE)"
exit $LASTEXITCODE
