#Requires -Version 7.5
param([switch]$SoVodka)
$ErrorActionPreference = 'Stop'
$launch = "$PSScriptRoot/../evidencias/otimizacao-profunda/baseline-jogo.ps1"
& $launch -Braco profunda-ref -Modelo70 -SemFG -MedirMemoria -MedirGpu -MedirSegundos 30 -Tag migracao-ref-off -Executar
& $launch -Braco vodka-0.5.2 -Modelo70 -SemFG -PrepararMinutos 25 -MedirSegundos 30 -Tag migracao-vodka052-off -Executar
if(!$SoVodka){
    & $launch -Braco clancy-1.7.5 -Modelo70 -SemFG -MedirSegundos 30 -Tag migracao-clancy175-off -Executar
}
exit 0
