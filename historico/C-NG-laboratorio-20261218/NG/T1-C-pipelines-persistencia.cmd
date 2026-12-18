@echo off
setlocal
chcp 65001 >nul
echo Sant-VI NG C2 - T1 rodada C (persistencia: fechar e reabrir)
echo Antes: rode C:\Users\joaop\Projetos\Sant-VI\pausar-fila.cmd e conecte o fone (o script confere os dois).
echo Mesmo trajeto: F7 no inicio, F8 no fim, depois feche o jogo.
echo.
pwsh -NoProfile -ExecutionPolicy Bypass -File "C:\Users\joaop\Projetos\Sant-VI\NG\frentes-c2\P\ng\ferramentas\t1-pso.ps1" -Rodada c-persistencia
set "CODIGO=%ERRORLEVEL%"
echo.
echo Terminou com codigo %CODIGO%. Resultado na pasta NG\medicoes (t1-pso.txt).
pause
exit /b %CODIGO%
