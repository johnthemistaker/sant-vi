@echo off
setlocal
chcp 65001 >nul
pwsh.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp06-comparar-sant-vi-ng-c2.ps1" %*
set "RC=%ERRORLEVEL%"
echo.
echo Codigo %RC%. Use 4-liberar-fila.cmd quando terminar de jogar.
pause
exit /b %RC%
