$ErrorActionPreference = 'Stop'
$launch = "$PSScriptRoot/baseline-jogo.ps1"
& $launch -Executar -Modelo70 -Braco profunda-churn -Churn -MedirGpu -SemFG -MedirSegundos 60 -Tag churn-fg-off
& $launch -Executar -Modelo70 -Braco profunda-churn -Churn -MedirGpu -EsperarPso -MedirSegundos 120 -Tag churn-fg-2x
exit 0
