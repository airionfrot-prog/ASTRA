@echo off
setlocal
cd /d "%~dp0"
if not defined ASTRID_PYTHON set "ASTRID_PYTHON=python.exe"
"%ASTRID_PYTHON%" scripts\doctor.py --target runtime --strict || exit /b 1
if not exist "apps\desktop\src-tauri\target\release\astrid.exe" (
  echo Build ASTRID first using ASTRID.cmd
  pause
  exit /b 1
)
if defined ASTRID_DATA_DIR (
  "%ASTRID_PYTHON%" -c "import os,pathlib,sys;sys.exit(0 if pathlib.Path(os.environ['ASTRID_DATA_DIR']).is_absolute() else 2)" || (
    echo ERROR: ASTRID_DATA_DIR must be an absolute owner-selected folder.
    exit /b 2
  )
  if "%ASTRID_REVIEW%"=="1" (
    echo ERROR: Select either ASTRID_DATA_DIR or the review profile, not both.
    exit /b 2
  )
  set "WEBVIEW2_USER_DATA_FOLDER=%ASTRID_DATA_DIR%\webview2"
) else if "%ASTRID_REVIEW%"=="1" (
  set "WEBVIEW2_USER_DATA_FOLDER=%~dp0.demo\review\webview2"
) else (
  set "WEBVIEW2_USER_DATA_FOLDER=%~dp0.demo\webview2"
)
"apps\desktop\src-tauri\target\release\astrid.exe"
