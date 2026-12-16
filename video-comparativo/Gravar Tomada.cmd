@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -B -X utf8 "%~dp0gravar_facil.py" %*
set "rc=%errorlevel%"
echo.
pause
exit /b %rc%
