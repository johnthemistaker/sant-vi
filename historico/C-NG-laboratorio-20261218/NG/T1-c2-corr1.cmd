@echo off
setlocal
chcp 65001 >nul
rem Partida T1 da corr1 (pacote integrado de2509b63), DS4 nativo via SDL3.
rem 06/12 13:00 (coordenador): GUARDA=off passa LARP_PSO_GUARDA_VRAM=off ao runtime (retencao como no braco da A).
rem Motivo medido: no ensaio de menu, 5.036 PSOs vivos nao ocuparam VRAM dedicada (1,46 GiB do inicio ao fim),
rem entao a poda da guarda no jogo (acima de 90% do orcamento) so descartaria PSOs prontos. Para o padrao da frente P: GUARDA=on.
set "SHA9=de2509b63"
set "GUARDA=off"
set "PACOTE=%~dp0pacotes\ng-c2corr1-%SHA9%"
set "DADOS=%~dp0dados\c2-corr1-%SHA9%"
set "TITULO=%~dp0..\gta-6\GTA6.Xbox.v1.0.2.1\game_scarlett_master.exe"
set "CACHESEMENTE=%~dp0dados\c2-b68233be6\cache\series-s-release-c2-pso"
set "PSOC1=%~dp0dados\cache\8edb28cf862f-7C1283884EDB-series-s-leve\pipelines"
set "CONTROLE=sdl"
if not exist "%PACOTE%\ferramentas-c2\jogar-c2.ps1" exit /b 2
if not exist "%DADOS%\saves-base\data\" (
    echo Prepare a copia isolada do save-base em "%DADOS%\saves-base\data".
    exit /b 2
)
echo Antes de jogar, conecte o fone e confirme o UAC do PresentMon quando aparecer.
echo No trecho da rota, Ctrl+Shift+F7 inicia e Ctrl+Shift+F8 encerra. Feche o jogo pela janela.
pwsh.exe -NoProfile -ExecutionPolicy Bypass -File "C:\ReC-relatorios\_work\sant-vi-ng-c1-20261205\pausar-fila.ps1"
if errorlevel 1 exit /b %errorlevel%
pwsh.exe -NoProfile -ExecutionPolicy Bypass -Command "& '%PACOTE%\ferramentas-c2\jogar-c2.ps1' -Braco c2-pso -Controle %CONTROLE% -Pacote '%PACOTE%' -Titulo '%TITULO%' -DadosC2 '%DADOS%' -CacheIdentidade series-s-release -CacheSemente '%CACHESEMENTE%' -PsoSeedC1 '%PSOC1%' -SaveSeedC2 '%DADOS%\saves-base\data' -ChavesPso @{ LARP_PSO_GUARDA_VRAM = '%GUARDA%' } -ElevarPresentMon; exit $LASTEXITCODE"
set "RC=%ERRORLEVEL%"
echo Codigo %RC%. Resultado em "%DADOS%\medicoes".
pause
exit /b %RC%
