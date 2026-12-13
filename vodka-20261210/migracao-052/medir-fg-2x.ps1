#Requires -Version 7.5
$ErrorActionPreference = 'Stop'
$launch = "$PSScriptRoot/../evidencias/otimizacao-profunda/baseline-jogo.ps1"
& $launch -Braco profunda-ref -Modelo70 -EsperarPso -MedirMemoria -MedirGpu -MedirSegundos 60 -CaminharSegundos 3 -Tag migracao-ref-fg2x -Executar
& $launch -Braco vodka-0.5.2 -Modelo70 -MedirSegundos 60 -CaminharSegundos 3 -Tag migracao-vodka052-fg2x -Executar
& $launch -Braco clancy-1.7.5 -Modelo70 -MedirSegundos 60 -CaminharSegundos 3 -Tag migracao-clancy175-fg2x -Executar
exit 0
