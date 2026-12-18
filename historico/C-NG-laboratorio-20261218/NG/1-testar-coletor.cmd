@echo off
chcp 65001 >nul
title Sant-VI NG - teste do coletor (PresentMon)
echo Teste do PresentMon: abre uma janela pequena de teste (nao e o jogo) por uns 20 s.
echo Quando o Windows pedir, aceite o UAC do PresentMon. Resultado esperado: APROVADO.
echo.
pwsh -NoProfile -ExecutionPolicy Bypass -File "%~dp0ferramentas\testar-coletor.ps1" -Binario "%~dp0ferramentas\teste-present\present-smoke.exe"
echo.
pause