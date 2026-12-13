#Requires -Version 7.5
$ErrorActionPreference = 'Stop'
$launch = "$PSScriptRoot/../evidencias/otimizacao-profunda/baseline-jogo.ps1"
& $launch -Braco vodka-0.5.2 -Modelo70 -SemFG -PsoSobDemanda -PrepararMinutos 12 -MedirSegundos 30 -Tag migracao-vodka052-off-confirmacao -Executar
& $launch -Braco profunda-ref -Modelo70 -EsperarPso -MedirMemoria -MedirGpu -MedirSegundos 60 -CaminharSegundos 3 -Tag migracao-ref-fg2x -Executar
& $launch -Braco vodka-0.5.2 -Modelo70 -PsoSobDemanda -PrepararMinutos 12 -MedirSegundos 60 -CaminharSegundos 3 -Tag migracao-vodka052-fg2x -Executar
exit 0
