@echo off
"%LOCALAPPDATA%\Mark-LVIII\venv\Scripts\python.exe" -m pip install trimesh
if errorlevel 1 (echo 3D dependency installation failed. & pause & exit /b 1)
pause
