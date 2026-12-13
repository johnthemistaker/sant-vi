@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PATH=%SystemRoot%\System32;%SystemRoot%;%SystemRoot%\System32\Wbem;%SystemRoot%\System32\WindowsPowerShell\v1.0;%LOCALAPPDATA%\Microsoft\WindowsApps;%ProgramFiles%\PowerShell\7"
set "TEMP=%~dp0perfis\04\temporarios"
set "TMP=%TEMP%"
set "dry="
if /i "%~1"=="--dry-run" set "dry=-DryRun"
if not "%~1"=="" if not defined dry exit /b 2
"%LOCALAPPDATA%\Microsoft\WindowsApps\pwsh.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0suporte\start.ps1" -ProfileId 04 %dry%
set "code=%errorlevel%"
if not "%code%"=="0" if not defined dry (
 echo Sessao encerrada com codigo %code%. Consulte perfis\04\fila e perfis\04\sessoes.
 pause
)
exit /b %code%
