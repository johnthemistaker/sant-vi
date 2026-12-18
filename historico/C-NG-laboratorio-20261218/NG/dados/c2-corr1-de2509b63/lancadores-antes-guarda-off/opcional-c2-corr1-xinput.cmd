@echo off
setlocal
chcp 65001 >nul
rem Copiar para a raiz NG e preencher o SHA de nove caracteres do pacote integrado.
set "SHA9=de2509b63"
if "%SHA9%"=="EDITAR_SHA9" (
    echo Preencha SHA9 neste modelo antes de usar.
    exit /b 2
)
set "PACOTE=%~dp0pacotes\ng-c2corr1-%SHA9%"
set "DADOS=%~dp0dados\c2-corr1-%SHA9%"
set "TITULO=%~dp0..\gta-6\GTA6.Xbox.v1.0.2.1\game_scarlett_master.exe"
set "CACHESEMENTE=%~dp0dados\c2-b68233be6\cache\series-s-release-c2-pso"
set "PSOC1=%~dp0dados\cache\8edb28cf862f-7C1283884EDB-series-s-leve\pipelines"
set "CONTROLE=xinput"
if not exist "%PACOTE%\ferramentas-c2\jogar-c2.ps1" exit /b 2
if not exist "%DADOS%\saves-base\data\" (
    echo Prepare a copia isolada do save-base em "%DADOS%\saves-base\data".
    exit /b 2
)
echo Antes de jogar, conecte o fone e confirme o UAC do PresentMon quando aparecer.
echo No trecho da rota, Ctrl+Shift+F7 inicia e Ctrl+Shift+F8 encerra. Feche o jogo pela janela.
pwsh.exe -NoProfile -ExecutionPolicy Bypass -File "C:\ReC-relatorios\_work\sant-vi-ng-c1-20261205\pausar-fila.ps1"
if errorlevel 1 exit /b %errorlevel%
pwsh.exe -NoProfile -ExecutionPolicy Bypass -File "%PACOTE%\ferramentas-c2\jogar-c2.ps1" -Braco c2-pso -Controle %CONTROLE% -Pacote "%PACOTE%" -Titulo "%TITULO%" -DadosC2 "%DADOS%" -CacheIdentidade series-s-release -CacheSemente "%CACHESEMENTE%" -PsoSeedC1 "%PSOC1%" -SaveSeedC2 "%DADOS%\saves-base\data" -ElevarPresentMon
set "RC=%ERRORLEVEL%"
echo Codigo %RC%. Resultado em "%DADOS%\medicoes".
pause
exit /b %RC%
