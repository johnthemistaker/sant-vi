[CmdletBinding()]
param(
    [string]$Braco = 'controle',
    [switch]$Diagnostico,
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
$ng = $PSScriptRoot
$pacote = Join-Path $ng 'pacotes/ng-c2-b68233be6'
$dados = Join-Path $ng 'dados/c2-b68233be6'
$titulo = Join-Path (Split-Path -Parent $ng) 'gta-6/GTA6.Xbox.v1.0.2.1/game_scarlett_master.exe'
$bin = if ($Diagnostico) { 'bin-diag' } else { 'bin' }
$cache = if ($Diagnostico) { 'series-s-diag' } else { 'series-s-release' }
$seed = Join-Path $dados 'saves-base/data'
$psoSeed = Join-Path $ng 'dados/cache/8edb28cf862f-7C1283884EDB-series-s-leve/pipelines'
$launcher = Join-Path $pacote 'ferramentas-c2/jogar-c2.ps1'
& $launcher -Braco $Braco -Pacote $pacote -Titulo $titulo -DadosC2 $dados -CacheIdentidade $cache -SaveSeedC2 $seed -PsoSeedC1 $psoSeed -Bin $bin -ElevarPresentMon -DryRun:$DryRun
exit $LASTEXITCODE
