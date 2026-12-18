@echo off
setlocal
chcp 65001 >nul
rem T1 de pipelines direto no pacote integrado ng-c2-b68233be6, braco c2-pso (LARP_PSO_POLICY=manifesto).
rem Substitui T1-A/B/C (que usam o pacote dedicado da Frente P). Criado em 06/12/2026.
echo Sant-VI NG C2 - T1 de pipelines no pacote integrado b68233be6, braco c2-pso.
echo O mesmo comando serve para as 3 partidas (A fria semeada, B morna, C persistencia); o cache decide qual e.
echo Antes: fone conectado e jogo fechado. Confirme o UAC do PresentMon assim que aparecer (prazo de ~20 s).
echo Rota: save-base, Start, o mesmo trajeto de ~5 min da partida 2 da C1. Ctrl+Shift+F7 no inicio do trecho,
echo Ctrl+Shift+F8 no fim. Feche o jogo pela janela.
echo.
pwsh.exe -NoProfile -ExecutionPolicy Bypass -File "C:\ReC-relatorios\_work\sant-vi-ng-c1-20261205\pausar-fila.ps1"
if errorlevel 1 exit /b %errorlevel%
pwsh.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp06-comparar-sant-vi-ng-c2.ps1" -Braco c2-pso
set "RC=%ERRORLEVEL%"
echo.
echo Codigo %RC%. Resultado em NG\dados\c2-b68233be6\medicoes\c2-*. Avise antes da proxima partida.
pause
exit /b %RC%
