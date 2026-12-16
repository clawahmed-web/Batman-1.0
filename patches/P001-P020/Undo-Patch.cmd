@echo off
setlocal
"%LOCALAPPDATA%\Mark-LVIII\venv\Scripts\python.exe" "%~dp0install_patch.py" --undo
if errorlevel 1 (echo ROLLBACK FAILED & pause & exit /b 1)
pause
