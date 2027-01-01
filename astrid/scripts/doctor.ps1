. "$PSScriptRoot/runtime.ps1"
& $py -c "import sys,sqlite3,tkinter,tzdata;print(sys.version,'SQLite',sqlite3.sqlite_version,'Tk',tkinter.TkVersion,'tzdata',tzdata.__version__);print(sqlite3.connect(':memory:').execute('pragma compile_options').fetchall())"
if ($LASTEXITCODE) { exit 1 }
Get-PSDrive -PSProvider FileSystem | Select-Object Name,Free
foreach ($tool in 'node','npm','rustc','cargo','cl') {
 if (Get-Command $tool -ErrorAction SilentlyContinue) { & $tool --version } else { Write-Output "$tool unavailable" }
}
try { Get-CimInstance Win32_VideoController | Select-Object Name } catch { Write-Output 'GPU unknown' }
