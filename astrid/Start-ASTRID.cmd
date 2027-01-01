@echo off
setlocal
cd /d "%~dp0"
set "ASTRID_PYTHON=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%ASTRID_PYTHON%" set "ASTRID_PYTHON=python.exe"
if not exist "apps\desktop\src-tauri\target\release\astrid.exe" (
  echo Build ASTRID first using ASTRID.cmd
  pause
  exit /b 1
)
if defined ASTRID_REVIEW (
  set "WEBVIEW2_USER_DATA_FOLDER=%~dp0.demo\review\webview2"
) else (
  set "WEBVIEW2_USER_DATA_FOLDER=%~dp0.demo\webview2"
)
"apps\desktop\src-tauri\target\release\astrid.exe"
