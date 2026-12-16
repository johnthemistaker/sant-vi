@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
set "PATH=%SystemRoot%\System32;%SystemRoot%;%SystemRoot%\System32\Wbem"
set "TEMP=%~dp0temporarios"
set "TMP=%TEMP%"
set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%PY%" exit /b 3
if not "%~2"=="" exit /b 2
if /i "%~1"=="--dry-run" (
  "%PY%" -I -B -X utf8 "%~dp0suporte\iniciar.py" --dry-run
  exit /b
)
if not "%~1"=="" exit /b 2
"%PY%" -I -B -X utf8 "C:\Sant-VI-dev\bancada-preparar-run.py" sant-vi || (
  echo Falha ao restaurar seed v33.
  pause
  exit /b 1
)
"%PY%" -I -B -X utf8 "%~dp0suporte\iniciar.py"
set "rc=%errorlevel%"
if not "%rc%"=="0" (
  echo Codigo %rc%. Consulte a pasta logs.
  pause
)
exit /b %rc%
