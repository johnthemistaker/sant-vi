@echo off
setlocal
chcp 65001 >nul
echo Sant-VI NG C2 - T1 rodadas D e E (automaticas, so menu, ~40 min)
echo Antes: rode C:\Users\joaop\Projetos\Sant-VI\pausar-fila.cmd e conecte o fone (o script confere os dois).
echo Nao use o PC enquanto roda: o jogo abre e fecha sozinho varias vezes.
echo.
pwsh -NoProfile -ExecutionPolicy Bypass -File "C:\ReC-relatorios\_work\sant-vi-ng-c2-impl-20261206\t1-de-automatico.ps1" 
set "CODIGO=%ERRORLEVEL%"
echo.
echo Terminou com codigo %CODIGO%. Resultado na pasta NG\medicoes (t1-pso.txt).
pause
exit /b %CODIGO%
