$ErrorActionPreference = 'Stop'
& "$PSScriptRoot/baseline-jogo.ps1" -Executar -Modelo70 -Braco profunda-churn -Churn -EsperarPso -MedirGpu -MedirSegundos 120 -TexBlockMiB 16 -Tag churn-fg-2x-bloco16
exit 0
