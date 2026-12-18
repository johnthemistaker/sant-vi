@echo off
chcp 65001 >nul
title Sant-VI NG - Candidata 1 (modo diagnostico, so quando o Claude pedir)
echo Modo diagnostico: executavel diag e log detalhado. Usa um cache proprio; a primeira abertura pode demorar.
pwsh -NoProfile -ExecutionPolicy Bypass -File "C:\ReC-relatorios\_work\sant-vi-ng-c1-20261205\pausar-fila.ps1"
pwsh -NoProfile -ExecutionPolicy Bypass -File "%~dp0ferramentas\jogar-ng.ps1" -Braco c1 -Modo diagnostico -Pacote "%~dp0pacotes\ng-c1-8edb28cf8"
echo.
echo A fila continua pausada. Depois da ultima partida do dia, rode 4-liberar-fila.cmd.
pause