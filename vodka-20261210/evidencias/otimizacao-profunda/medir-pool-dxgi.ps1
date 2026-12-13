param([ValidateRange(50,90)][int]$Percentual=55)
$ErrorActionPreference = 'Stop'
$launcher = "$PSScriptRoot/baseline-jogo.ps1"
$options = @{Braco='profunda-pool'; Modelo70=$true; Churn=$true; SemFG=$true; MedirGpu=$true}
$plan = & $launcher @options -PoolTotalPct $Percentual | ConvertFrom-Json
if($plan.environment.LARP_STREAM_TOTAL_DXGI_PCT -ne [string]$Percentual -or
    $plan.environment.LARP_FRAME_GENERATION -ne 'off' -or
    $plan.environment.LARP_RT_FAST_TRACE -or $plan.environment.LARP_TEX_BLOCK_MB){
    throw 'O perfil de pool total divergiu do controle FG off'
}
& $launcher @options -Executar -MedirSegundos 60 -PoolTotalPct $Percentual -Tag "vram-pool-dxgi-$Percentual"
& $launcher @options -Executar -MedirSegundos 60 -Tag vram-pool-native
exit 0
