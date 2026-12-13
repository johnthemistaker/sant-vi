$ErrorActionPreference = 'Stop'
$launcher = "$PSScriptRoot/baseline-jogo.ps1"
$options = @{Braco='profunda-churn'; Modelo70=$true; Churn=$true; SemFG=$true; MedirGpu=$true; FlagsRtDoTitulo=$true}
$plan = & $launcher @options | ConvertFrom-Json
if($plan.environment.LARP_RT_FAST_TRACE -ne '0' -or $plan.environment.LARP_FRAME_GENERATION -ne 'off'){
    throw 'O perfil de RT divergiu da referência FG off'
}
& $launcher @options -Executar -MedirSegundos 60 -Tag vram-rt-flags-titulo
exit 0
