$ErrorActionPreference='Stop'
& "$PSScriptRoot/baseline-jogo.ps1" -Executar -Modelo70 -SemFG -MedirSegundos 15 -Braco profunda-opt -Tag r11-b-curto
& "$PSScriptRoot/baseline-jogo.ps1" -Executar -Modelo70 -SemFG -MedirSegundos 15 -Braco profunda-ref -Tag r11-a-curto
exit 0
