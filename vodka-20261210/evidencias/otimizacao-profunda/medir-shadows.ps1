$ErrorActionPreference = 'Stop'
$launch = "$PSScriptRoot/baseline-jogo.ps1"
$opts = @{Braco='profunda-shadows'; Modelo70=$true; Churn=$true; EsperarPso=$true; MedirGpu=$true}
$plan = & $launch @opts -ShadowHeadroomMiB 768 | ConvertFrom-Json
if($plan.environment.LARP_SHADOW_HEADROOM_MB -ne '768' -or $plan.environment.LARP_FRAME_GENERATION -ne '2x' -or $plan.environment.LARP_TEX_BLOCK_MB){
    throw 'O braço de cópias divergiu do perfil de VRAM de referência'
}
& $launch @opts -Executar -MedirSegundos 120 -ShadowHeadroomMiB 768 -Tag churn-fg-2x-shadow768
exit 0
