$ErrorActionPreference = 'Stop'
$launch = "$PSScriptRoot/baseline-jogo.ps1"
& $launch -Executar -Modelo70 -Braco profunda-rtfix -SemFG -Churn -MedirGpu -MedirSegundos 60 -Tag vram-rt-compaction
exit 0
