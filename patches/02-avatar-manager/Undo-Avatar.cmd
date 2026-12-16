@echo off
"%LOCALAPPDATA%\Mark-LVIII\venv\Scripts\python.exe" "%~dp0install_avatar.py" --undo
if errorlevel 1 (echo Restore failed. & pause & exit /b 1)
pause
