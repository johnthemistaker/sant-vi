@echo off
setlocal
chcp 65001 >nul
set "C2=C:\ReC-relatorios\_work\sant-vi-ng-c2-impl-20261206"
set "PM=%~dp0pacotes\ng-c2-b68233be6\ferramentas-c2\presentmon"
echo T0 Sant-VI NG C2. Com a fila liberada e o jogo fechado, aguarde a Frente I2.
echo Confirme o UAC do PowerShell dedicado ao PresentMon e deixe a sonda visivel.
pwsh.exe -NoProfile -ExecutionPolicy Bypass -File "%C2%\fila-c2.ps1" -Frente I2 -Nome i2-r2-t0-uac -DuracaoMaxMin 5 -Comando "& { if ((git rev-parse --short HEAD) -ne 'b68233b') { throw 'O worktree I2 nao corresponde a este pacote.' }; & ./ng/ferramentas-c2/executar-t0.ps1 -Saida (Join-Path '%C2%\frente-I2' ('t0-r2-uac-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))) -PresentMonDir '%PM%' -ElevarPresentMon }"
set "RC=%ERRORLEVEL%"
echo Codigo %RC%. Resultado em "%C2%\frente-I2\t0-r2-uac-*\resultado-t0.json".
pause
exit /b %RC%
