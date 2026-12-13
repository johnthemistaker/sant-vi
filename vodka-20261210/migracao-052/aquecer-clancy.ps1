#Requires -Version 7.5
param([ValidateRange(1,600)][int]$PrepararMinutos=30)
$ErrorActionPreference = 'Stop'
$launch = "$PSScriptRoot/../evidencias/otimizacao-profunda/baseline-jogo.ps1"
& $launch -Braco clancy-1.7.5 -Modelo70 -SemFG -PrepararMinutos $PrepararMinutos -MedirSegundos 30 -Tag migracao-clancy-aquecimento -Executar
exit 0
