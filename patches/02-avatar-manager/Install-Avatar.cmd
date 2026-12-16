@echo off
setlocal
set "PY=%LOCALAPPDATA%\Mark-LVIII\venv\Scripts\python.exe"
if not exist "%PY%" (echo MARK Python environment not found. & pause & exit /b 1)
"%PY%" "%~dp0install_avatar.py"
if errorlevel 1 (echo Installation failed. & pause & exit /b 1)
echo Success. Restart MARK.
pause
