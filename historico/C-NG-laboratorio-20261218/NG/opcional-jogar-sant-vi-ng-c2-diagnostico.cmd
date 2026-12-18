@echo off
setlocal
chcp 65001 >nul
pwsh.exe -NoProfile -ExecutionPolicy Bypass -File "C:\ReC-relatorios\_work\sant-vi-ng-c1-20261205\pausar-fila.ps1"
if errorlevel 1 exit /b %errorlevel%
pwsh.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp06-comparar-sant-vi-ng-c2.ps1" -Diagnostico -Braco c2-breakdown
set "RC=%ERRORLEVEL%"
echo.
echo Codigo %RC%. Use 4-liberar-fila.cmd quando terminar de jogar.
pause
exit /b %RC%
