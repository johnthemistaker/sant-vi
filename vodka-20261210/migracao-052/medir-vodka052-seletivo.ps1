#Requires -Version 7.5
$ErrorActionPreference = 'Stop'
$launch = "$PSScriptRoot/../evidencias/otimizacao-profunda/baseline-jogo.ps1"
& $launch -Braco vodka-0.5.2 -Modelo70 -SemFG -PsoSobDemanda -PrepararMinutos 20 -MedirSegundos 45 -Tag migracao-vodka052-aquecimento-rota -Executar
& $launch -Braco vodka-0.5.2 -Modelo70 -SemFG -PsoSobDemanda -MedirSegundos 30 -Tag migracao-vodka052-off-seletivo -Executar
exit 0
