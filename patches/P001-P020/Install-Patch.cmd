@echo off
setlocal
set "PY=%LOCALAPPDATA%\Mark-LVIII\venv\Scripts\python.exe"
if not exist "%PY%" (echo MARK Python not found. & pause & exit /b 1)
"%PY%" "%~dp0install_patch.py"
if errorlevel 1 (echo UPDATE FAILED - read the error above. & pause & exit /b 1)
echo UPDATE INSTALLED
pause
