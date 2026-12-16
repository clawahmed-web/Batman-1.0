@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PY=%LOCALAPPDATA%\Mark-LVIII\venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Install MARK LVIII first using Install-Mark.cmd.
  pause
  exit /b 1
)
"%PY%" "%~dp0bridge_install.py"
if errorlevel 1 (
  pause
  exit /b 1
)
echo Restart MARK after configuring bridge-services.json.
pause
