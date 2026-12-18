@echo off
setlocal
chcp 65001 >nul
set "PSModulePath="
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0ferramentas\perfil-nvidia.ps1" -Acao restaurar %*
set "CODIGO=%ERRORLEVEL%"
pause
exit /b %CODIGO%
