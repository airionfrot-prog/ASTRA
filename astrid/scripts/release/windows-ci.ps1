# GitHub standard Windows runner only, disposable test profile. Never runs on an owner PC.
param([Parameter(Mandatory=$true)][ValidatePattern('^[0-9a-f]{40}$')][string]$SourceCommit)
$ErrorActionPreference='Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_OS -ne 'Windows' -or $env:GITHUB_REPOSITORY -ne 'airionfrot-prog/ASTRA') { throw 'CI runner only' }
function CheckExit([string]$step) { if ($LASTEXITCODE -ne 0) { throw "$step failed: $LASTEXITCODE" } }
function CheckHash($file,$hash) { $receipt=Get-FileHash -LiteralPath $file -Algorithm SHA256; if (-not $receipt -or $receipt.Hash.ToLowerInvariant() -ne $hash) { throw 'Official download digest mismatch' } }
$root=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$repo=(Resolve-Path (Join-Path $root '..')).Path
$actualCommit=& git -C $repo rev-parse HEAD;CheckExit 'exact Git source revision'
if ($actualCommit.Trim() -ne $SourceCommit) { throw 'Unexpected source SHA' }
$work=Join-Path $env:RUNNER_TEMP "astrid-release-$SourceCommit";if(Test-Path $work){throw 'CI scratch already exists'};New-Item -ItemType Directory $work | Out-Null
$inputs=Join-Path $work 'inputs';$wheelhouse=Join-Path $inputs 'wheelhouse';$builder=Join-Path $work 'builder';$payload=Join-Path $work 'payload';$out=Join-Path $env:GITHUB_WORKSPACE 'build-artifacts';foreach($d in @($inputs,$wheelhouse,$builder,$out)){New-Item -ItemType Directory $d | Out-Null}
$env:PIP_DISABLE_PIP_VERSION_CHECK='1';$env:PIP_CONFIG_FILE='NUL';$env:PIP_INDEX_URL='https://pypi.org/simple';$env:PIP_EXTRA_INDEX_URL='';$env:PIP_NO_CACHE_DIR='1';$env:PYTHONDONTWRITEBYTECODE='1'
# Build host Python does not ship. Prepare pinned builder wheels from public PyPI.
& python -m pip download --only-binary=:all: --no-deps --dest $builder -r (Join-Path $root 'scripts/release/requirements-builder.txt');CheckExit 'builder wheels'
# Check wheel bytes with stdlib metadata before installing the pinned builder.
& python (Join-Path $root 'scripts/release/ci_inputs.py') --inputs $builder --builder-only;CheckExit 'builder wheel digest'
& python -m pip install --no-index --no-deps --only-binary=:all: --find-links $builder -r (Join-Path $root 'scripts/release/requirements-builder.txt');CheckExit 'builder pinned install'
# Python 3.12.10 is the last official binary installer, but it lacks subsequent
# security fixes. Build official 3.12.16 source (PSF), then upstream embed layout.
$pyVersion='3.12.16';$sourceArchive=Join-Path $work "Python-$pyVersion.tgz"
Invoke-WebRequest -UseBasicParsing -Uri "https://www.python.org/ftp/python/$pyVersion/Python-$pyVersion.tgz" -OutFile $sourceArchive
$pySourceSha='710c3e75dac8b2f258d9cd0f76e5c4c2e9175fac9e249c98901552f7cf33b7dd';CheckHash $sourceArchive $pySourceSha
& tar.exe -xzf $sourceArchive -C $work;CheckExit 'CPython source extraction'
$cp=Join-Path $work "Python-$pyVersion";$build=Join-Path $cp 'PCbuild/amd64';$env:PYTHON=(Get-Command python.exe).Source
Push-Location $cp
# MSBuild imports environment variables as properties. Avoid passing property
# assignments through build.bat's %1..%9 parser, which splits on '=' (MSB1008).
$env:PlatformToolset='v143';$env:BasePlatformToolset='v143'
try { & (Join-Path $cp 'PCbuild/build.bat') -e -p x64 -c Release --no-tkinter;CheckExit 'CPython source build (MSVC v143)' } finally { Pop-Location }
$embedded=Join-Path $inputs "python-$pyVersion-embed-amd64.zip";$py=Join-Path $build 'python.exe'
& $py -c "import sys,sqlite3,ssl;assert sys.version.split()[0]=='$pyVersion';sqlite3.connect(':memory:').execute('create virtual table v using fts5(x)');print(ssl.OPENSSL_VERSION)";CheckExit 'CPython runtime FTS/SSL smoke'
& $py (Join-Path $cp 'PC/layout') -s $cp -b $build --preset-embed --zip $embedded;CheckExit 'CPython embedded layout'
& python -m pip download --only-binary=:all: --dest $wheelhouse -r (Join-Path $root 'requirements.lock') -r (Join-Path $root 'requirements-office.txt');CheckExit 'Windows wheelhouse'
# Production UI is embedded by Tauri; the source-controlled local GenOffice
# browser assets are built by npm's exact prebuild (no EE vendor payload).
Push-Location (Join-Path $root 'apps/desktop')
try {
 & npm ci --no-audit --no-fund;CheckExit 'npm ci'
 & npm run build;CheckExit 'production UI'
 & cargo build --locked --release --manifest-path src-tauri/Cargo.toml --target-dir (Join-Path $work 'cargo-target');CheckExit 'Rust native build'
 & cargo metadata --locked --format-version 1 --filter-platform x86_64-pc-windows-msvc --manifest-path src-tauri/Cargo.toml | Set-Content (Join-Path $work 'cargo-metadata.json') -Encoding utf8;CheckExit 'Rust dependency metadata'
 & python (Join-Path $root 'scripts/release/ci_notices.py') --desktop (Get-Location).Path --cargo-metadata (Join-Path $work 'cargo-metadata.json') --wheelhouse $wheelhouse --output (Join-Path $inputs 'THIRD-PARTY-NOTICES.txt');CheckExit 'dependency license receipts'
 Copy-Item (Join-Path $work 'cargo-target/release/astrid.exe') (Join-Path $inputs 'astrid.exe')
} finally { Pop-Location }
& python (Join-Path $root 'scripts/release/ci_inputs.py') --inputs $inputs --commit $SourceCommit --python-version $pyVersion;CheckExit 'reviewed exact input manifest'
$release=Join-Path $root 'scripts/release/release.py';$stageRaw=& python $release stage --inputs $inputs --output $payload --confirm-stage;CheckExit 'verified Windows stage';$stage=($stageRaw|Select-Object -Last 1|ConvertFrom-Json);if(-not $stage.staged){throw 'No staged payload'};$mh=$stage.manifestSha256
& python $release verify --payload $payload --manifest-sha256 $mh;CheckExit 'payload verify'
& python $release zip --payload $payload --manifest-sha256 $mh --output (Join-Path $out 'ASTRID-Windows-x64-portable.zip');CheckExit 'portable archive'
# Only official Inno Setup 6 compiler. Use preinstalled signed runner copy, or
# exact signed 6.7.3 installer in this disposable runner, never on a user PC.
$iscc=Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6/ISCC.exe'
if(-not(Test-Path $iscc)){
 $inno=Join-Path $work 'innosetup-6.7.3.exe';Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/jrsoftware/issrc/releases/download/is-6_7_3/innosetup-6.7.3.exe' -OutFile $inno
 CheckHash $inno '9c73c3bae7ed48d44112a0f48e66742c00090bdb5bef71d9d3c056c66e97b732'
 $sig=Get-AuthenticodeSignature $inno;if($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Pyrsys B\.V\.|Martijn Laan'){throw 'Inno installer signature not approved'}
 $innoDir=Join-Path $work 'Inno';$p=Start-Process $inno -ArgumentList @('/CURRENTUSER','/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-',"/DIR=`"$innoDir`"") -PassThru -Wait
 if($p.ExitCode -ne 0){throw 'Inno setup on CI failed'};$iscc=Join-Path $innoDir 'ISCC.exe'
}
$sig=Get-AuthenticodeSignature $iscc;if($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Pyrsys B\.V\.|Martijn Laan'){throw 'Compiler Authenticode not approved'}
$compilerHash=(Get-FileHash -LiteralPath $iscc -Algorithm SHA256).Hash.ToLowerInvariant();$compilerVersion=(Get-Item $iscc).VersionInfo.FileVersion
$instOutput=Join-Path $work 'installer';$installerRaw=& python $release installer --payload $payload --manifest-sha256 $mh --output $instOutput --compiler $iscc --compiler-sha256 $compilerHash --confirm-compile;CheckExit 'real installer compile'
$installerRaw|Write-Host;$setup=Get-ChildItem $instOutput -Filter '*-unsigned-setup.exe'|Select-Object -First 1;if(-not $setup){throw 'No EXE generated'};$outExe=Join-Path $out 'ASTRID-Windows-x64-unsigned-setup.exe';Copy-Item $setup.FullName $outExe
# Run the real compiled Setup on disposable custom directories containing spaces.
# Per-release links avoid overwriting shortcuts from another version. The first
# invocation deliberately omits /TASKS to verify the default checkbox choice.
$releaseManifest=Get-Content -LiteralPath (Join-Path $payload 'ASTRID_RELEASE.json') -Raw|ConvertFrom-Json
$releaseId=$releaseManifest.version+'-'+$mh.Substring(0,12)
$desktopDir=[Environment]::GetFolderPath([Environment+SpecialFolder]::DesktopDirectory)
$programsDir=[Environment]::GetFolderPath([Environment+SpecialFolder]::Programs)
if(-not $desktopDir -or -not $programsDir){throw 'Runner shell folders unavailable'}
$desktopLink=Join-Path $desktopDir "ASTRID $releaseId.lnk";$startLink=Join-Path $programsDir "ASTRID $releaseId.lnk"
if((Test-Path -LiteralPath $desktopLink) -or (Test-Path -LiteralPath $startLink)){throw 'Existing release shortcut in supposedly clean runner'}
$shell=New-Object -ComObject WScript.Shell
function InvokeSetup([string]$destination,[string]$log,[string]$taskArg='') {
 $argsList=@('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-','/LANG=english',"/LOG=`"$log`"")
 if($destination){$argsList+=("/DIR=`"$destination`"")};if($taskArg){$argsList+=$taskArg}
 $p=Start-Process $outExe -ArgumentList $argsList -Wait -PassThru
 return $p.ExitCode
}
function RequireSetup([string]$destination,[string]$log,[string]$taskArg='') {
 $code=InvokeSetup $destination $log $taskArg;if($code -ne 0){throw "Installer returned nonzero: $code"}
}
function CheckShortcut([string]$linkPath,[string]$destination) {
 if(-not(Test-Path -LiteralPath $linkPath -PathType Leaf)){throw "Missing shortcut: $linkPath"}
 $shortcut=$shell.CreateShortcut($linkPath);$target=Join-Path $destination 'ASTRID.exe'
 if(($shortcut.TargetPath -ne $target) -or ($shortcut.WorkingDirectory -ne $destination) -or ($shortcut.Arguments -ne '')){throw 'Wrong shortcut target, working directory or arguments'}
 if($shortcut.IconLocation -notmatch '^(.*),\s*0$'){throw 'Invalid shortcut icon index'}
 if($Matches[1].Trim().Trim('"') -ne $target){throw 'Wrong shortcut icon file'}
}
function CheckInstalled([string]$destination) {
 & python $release verify-installed --payload $destination --manifest-sha256 $mh;CheckExit 'installed payload verification'
 CheckShortcut $startLink $destination
}
function RemoveInstall([string]$destination,[string]$log) {
 $uninstaller=Join-Path $destination 'unins000.exe';if(-not(Test-Path -LiteralPath $uninstaller -PathType Leaf)){throw 'Missing uninstaller'}
 $p=Start-Process $uninstaller -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',"/LOG=`"$log`"") -PassThru -Wait
 if($p.ExitCode -ne 0){throw 'Uninstaller returned nonzero'}
 if((Test-Path -LiteralPath $desktopLink) -or (Test-Path -LiteralPath $startLink) -or (Test-Path -LiteralPath (Join-Path $destination 'ASTRID.exe'))){throw 'Uninstaller left this release shortcut or executable'}
}
function SmokeInstalled([string]$destination,[string]$profile,[string]$label) {
 $env:ASTRID_DATA_DIR=$profile;$env:ASTRID_OFFICE_WEB_ENABLE='0';$env:ASTRID_REVIEW='0'
 Push-Location (Join-Path $destination 'app')
 try {
  $coreResult='{"action":"day","date":""}' | & (Join-Path $destination 'runtime/python.exe') -B -I -m core.api.desktop
  CheckExit 'installed embedded core';if(-not ($coreResult|Select-Object -Last 1|ConvertFrom-Json).date){throw 'Installed profile smoke invalid'}
 } finally { Pop-Location }
 # Actual native boot from the selected directory; not interactive GUI acceptance.
 $proc=Start-Process (Join-Path $destination 'ASTRID.exe') -PassThru -WorkingDirectory $destination -RedirectStandardError (Join-Path $work "$label-native-stderr.txt") -RedirectStandardOutput (Join-Path $work "$label-native-stdout.txt")
 $alive=$false;try { Start-Sleep -Seconds 12;$proc.Refresh();$alive=-not $proc.HasExited;if(-not $alive){throw 'Native executable exited during boot'} } finally { if(-not $proc.HasExited){$null=$proc.CloseMainWindow();if(-not $proc.WaitForExit(5000)){Stop-Process -Id $proc.Id -Force}} }
 if(-not $alive){throw 'Native boot gate failed'}
}
# Nonempty directory safety: no data overwritten by a custom path.
$occupied=Join-Path $work 'unrelated occupied folder';New-Item -ItemType Directory $occupied|Out-Null;$marker=Join-Path $occupied 'keep.txt';Set-Content -LiteralPath $marker -Value 'unrelated fixture' -Encoding ascii;$before=(Get-FileHash -LiteralPath $marker -Algorithm SHA256).Hash
$refused=InvokeSetup $occupied (Join-Path $work 'refused.log') '/MERGETASKS=!desktopicon'
if($refused -eq 0 -or (Get-FileHash -LiteralPath $marker -Algorithm SHA256).Hash -ne $before -or @(Get-ChildItem -LiteralPath $occupied -Force).Count -ne 1){throw 'Unsafe occupied folder accepted or modified'}
$install=Join-Path $work 'custom installation with spaces';$smokeProfile=Join-Path $work 'fresh profile selected';$installLog=Join-Path $work 'install.log'
RequireSetup $install $installLog
CheckInstalled $install;CheckShortcut $desktopLink $install
SmokeInstalled $install $smokeProfile 'selected'
# Reinstall the same release, with no /DIR; previous path must be reused.
RequireSetup '' (Join-Path $work 'reinstall-no-shortcut.log') '/MERGETASKS=!desktopicon'
CheckInstalled $install;if(Test-Path -LiteralPath $desktopLink){throw 'Deselected desktop shortcut remains after reinstall'}
RequireSetup '' (Join-Path $work 'reinstall-shortcut.log') '/MERGETASKS=desktopicon'
CheckInstalled $install;CheckShortcut $desktopLink $install
RemoveInstall $install (Join-Path $work 'uninstall-selected.log')
if(-not(Test-Path -LiteralPath $smokeProfile -PathType Container)){throw 'Uninstall removed the external profile'}
# Independent clean install with unchecked task and a different custom path.
$otherInstall=Join-Path $work 'second installation without shortcut';$otherProfile=Join-Path $work 'fresh profile unchecked'
RequireSetup $otherInstall (Join-Path $work 'install-unchecked.log') '/MERGETASKS=!desktopicon'
CheckInstalled $otherInstall;if(Test-Path -LiteralPath $desktopLink){throw 'Unchecked desktop shortcut created'}
SmokeInstalled $otherInstall $otherProfile 'unchecked'
RemoveInstall $otherInstall (Join-Path $work 'uninstall-unchecked.log')
if(-not(Test-Path -LiteralPath $otherProfile -PathType Container)){throw 'Uninstall removed the second external profile'}
$nativeAlive=$true
Write-Host 'Custom paths, default and unchecked links, shortcut target/icon, same-release reinstall and uninstall passed.'
$qa=[ordered]@{sourceCommit=$SourceCommit;platform='windows-x64';compiled=$true;signed=$false;installerRan=$true;installedHashesVerified=$true;installedCoreFreshProfile=$true;nativeProcessSurvived12Seconds=$nativeAlive;nativeInteractiveGuiAccepted=$false;customInstallPathsWithSpaces=$true;desktopShortcutDefaultChecked=$true;desktopShortcutUncheckedFresh=$true;desktopShortcutTargetWorkingDirIconVerified=$true;sameReleaseReinstallKeepsPathAndReappliesShortcut=$true;uninstallRemovesOwnLinksPreservesProfiles=$true;occupiedDirectoryRefused=$true;installerInteractiveWizardAccepted=$false;onlyOfficeServiceBundled=$false;remoteAccountAcceptance=$false;pythonVersion=$pyVersion;pythonSourceSha256=$pySourceSha;compilerVersion=$compilerVersion;compilerSha256=$compilerHash;manifestSha256=$mh}
$qa|ConvertTo-Json -Depth 6|Set-Content (Join-Path $out 'WINDOWS-CI-QA.json') -Encoding utf8
Copy-Item (Join-Path $payload 'ASTRID_RELEASE.json') $out;Copy-Item (Join-Path $inputs 'reviewed-inputs.json') $out;Copy-Item (Join-Path $inputs 'THIRD-PARTY-NOTICES.txt') $out
Get-ChildItem $out -File|Sort-Object Name|ForEach-Object { "$( (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant() )  $($_.Name)" }|Set-Content (Join-Path $out 'SHA256SUMS.txt') -Encoding ascii
# The Actions pwsh wrapper propagates stale LASTEXITCODE from prior native
# commands even after this script's explicit CheckExit gates and successful
# shutdown/output. Return success only after every gate and artifact receipt.
if (-not $nativeAlive) { throw 'Native boot gate failed' }
foreach($required in @('WINDOWS-CI-QA.json','SHA256SUMS.txt','ASTRID-Windows-x64-unsigned-setup.exe','ASTRID-Windows-x64-portable.zip','ASTRID_RELEASE.json','reviewed-inputs.json','THIRD-PARTY-NOTICES.txt')) {
 if (-not (Test-Path -LiteralPath (Join-Path $out $required) -PathType Leaf)) { throw 'Final verification artifact missing: '+$required }
}
Write-Host 'Installer+portable real native Windows smoke complete. Unsigned CI test build; not owner-machine acceptance.'
exit 0
