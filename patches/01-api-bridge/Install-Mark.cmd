@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
where py >nul 2>nul
if not errorlevel 1 (
  py -3.12 "%~dp0install.py"
  if not errorlevel 1 goto done
  py -3.12 -c "import sys" >nul 2>nul
  if not errorlevel 1 goto fail
  py -3.11 -c "import sys" >nul 2>nul
  if not errorlevel 1 (
    py -3.11 "%~dp0install.py"
    if errorlevel 1 goto fail
    goto done
  )
  py -3.13 -c "import sys" >nul 2>nul
  if not errorlevel 1 (
    py -3.13 "%~dp0install.py"
    if errorlevel 1 goto fail
    goto done
  )
)
where python >nul 2>nul
if errorlevel 1 (
  echo Install Python 3.12 from https://www.python.org/downloads/windows/ then retry.
  goto fail
)
python "%~dp0install.py"
if errorlevel 1 goto fail
:done
 echo Installation finished. Use the MARK LVIII desktop shortcut.
 pause
 exit /b 0
:fail
 echo Installation did not complete. See the error above.
 pause
 exit /b 1
