@echo off
setlocal
cd /d "%~dp0"
title flowlocal installer
echo.
echo  flowlocal installer (free offline dictation)
echo  ============================================

set PY=
py -3 --version >nul 2>&1 && set PY=py -3
if "%PY%"=="" python --version >nul 2>&1 && set PY=python
if "%PY%"=="" (
  echo.
  echo  Python 3.10+ is required but was not found.
  echo  Install it from https://www.python.org/downloads/  ^(tick "Add python.exe to PATH"^)
  echo  then double-click install.bat again.
  echo.
  pause
  exit /b 1
)

echo  [1/4] Creating environment...
%PY% -m venv .venv || goto :fail
echo  [2/4] Installing packages (a few minutes)...
.venv\Scripts\python.exe -m pip install --upgrade pip >nul
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto :fail

where nvidia-smi >nul 2>&1
if %errorlevel%==0 (
  echo  [3/4] NVIDIA GPU found - adding GPU acceleration ^(~1 GB^)...
  .venv\Scripts\python.exe -m pip install -r requirements-cuda.txt
) else (
  echo  [3/4] No NVIDIA GPU - using CPU ^(works fine^).
)

echo  [4/4] Creating shortcuts...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$w=New-Object -ComObject WScript.Shell; foreach($d in @([Environment]::GetFolderPath('Programs'),[Environment]::GetFolderPath('Desktop'))){ $s=$w.CreateShortcut((Join-Path $d 'flowlocal.lnk')); $s.TargetPath='%~dp0run_hidden.bat'; $s.WorkingDirectory='%~dp0'; $s.WindowStyle=7; $s.Description='flowlocal dictation'; $s.Save() }"

echo.
echo  Done! Starting flowlocal...
echo  - Hold RIGHT CTRL, talk, release: text is copied. Ctrl+V pastes it.
echo  - First start downloads the speech model once (~500 MB). Wait for the tray icon.
echo  - Right-click the tray icon (near the clock) for settings and "Launch at login".
echo.
start "" "%~dp0run_hidden.bat"
pause
exit /b 0

:fail
echo.
echo  Install failed. Scroll up for the error, or open an issue on GitHub.
pause
exit /b 1
