@echo off
setlocal
cd /d "%~dp0"
set "PATH=%ProgramFiles%\nodejs;%USERPROFILE%\.cargo\bin;%PATH%"
if exist "%USERPROFILE%\.rustup\toolchains\stable-x86_64-pc-windows-msvc\bin\cargo.exe" set "PATH=%USERPROFILE%\.rustup\toolchains\stable-x86_64-pc-windows-msvc\bin;%PATH%"
set "ASTRID_PYTHON=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%ASTRID_PYTHON%" set "ASTRID_PYTHON=python.exe"
echo Checking environment and building ASTRID. See build.log for progress.
call :build "%~1" >build.log 2>&1
if errorlevel 1 (
 type build.log
 pause
 exit /b 1
)
if /i "%~1"=="check" exit /b 0
"apps\desktop\src-tauri\target\release\astrid.exe"
exit /b %errorlevel%
:build
node -v || exit /b 1
call npm.cmd -v || exit /b 1
cargo -V || exit /b 1
rustc -V || exit /b 1
"%ASTRID_PYTHON%" -m unittest discover -s tests -v || exit /b 1
if /i "%~1"=="check" exit /b 0
cd apps\desktop || exit /b 1
if exist package-lock.json (
 call npm.cmd ci --no-audit --no-fund || exit /b 1
) else (
 call npm.cmd install --no-audit --no-fund || exit /b 1
)
call npm.cmd run desktop || exit /b 1
exit /b 0
