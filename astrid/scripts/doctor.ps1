param([ValidateSet('runtime','desktop','harness','android')][string]$Target='desktop',[switch]$Json,[switch]$Strict)
. "$PSScriptRoot/runtime.ps1"
$argsList=@('scripts/doctor.py','--target',$Target)
if($Json){$argsList+='--json'}
if($Strict){$argsList+='--strict'}
& $py @argsList
exit $LASTEXITCODE
