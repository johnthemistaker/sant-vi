@echo off
setlocal
chcp 65001 >nul
echo Sant-VI NG C2 - T1 rodada A (pipelines, cache novo semeado)
echo Antes: rode C:\Users\joaop\Projetos\Sant-VI\pausar-fila.cmd e conecte o fone (o script confere os dois).
echo Carregue o save-base, Start, faca o mesmo trajeto da partida 2 da C1 (~5 min): Ctrl+Shift+F7 no inicio do trecho, Ctrl+Shift+F8 no fim, depois feche o jogo.
echo.
pwsh -NoProfile -ExecutionPolicy Bypass -File "C:\Users\joaop\Projetos\Sant-VI\NG\frentes-c2\P\ng\ferramentas\t1-pso.ps1" -Rodada a-fria
set "CODIGO=%ERRORLEVEL%"
echo.
echo Terminou com codigo %CODIGO%. Resultado na pasta NG\medicoes (t1-pso.txt).
pause
exit /b %CODIGO%
