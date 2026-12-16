$ErrorActionPreference='Stop'
$base='C:\Users\joaop\Projetos\Lancador'
. "$base\video-next.ps1"
$env:LARP_FRAME_GENERATION='4x'
$env:LARP_UPSCALER='fsr'
$env:LARP_FRAME_WARP='on'
$env:LARP_XESS_FG='4'
$cases=0
foreach($up in 'dlss','xess','off'){
 foreach($gen in 'dlss','xess'){
  foreach($fg in 'off','2x','3x','4x'){
   foreach($rr in 'off','on'){
    foreach($warp in 'off','on'){
     foreach($reflex in 'off','on','boost'){
      $txt="[picture]"+[char]10+(@("frame_generation = $fg","frame_generator = $gen","upscaler = $up","reflex = $reflex","frame_warp = $warp","ray_reconstruction = $rr","upscaler_mode = quality ; preset","frame_rate = 40","resolution = 1920x1080","[untested]","frame_generation = com-erro") -join [char]10)
      $bad = ($warp -eq 'on' -and ($reflex -eq 'off' -or ($fg -ne 'off' -and $gen -ne 'dlss') -or $up -ne 'dlss')) -or ($rr -eq 'on' -and $up -ne 'dlss') -or ($fg -ne 'off' -and $up -eq 'off') -or ($gen -eq 'xess' -and $fg -in '3x','4x')
      try{$e=Ler-OpcoesVideoNext $txt} catch {if(!$bad){throw};$cases++;continue}
      if(([bool]$e.LARP_FRAME_WARP_WITH_FG -ne ($fg -ne 'off' -and $warp -eq 'on' -and $gen -eq 'dlss')) -or $bad -or $e.LARP_RR -ne $rr -or $e.LARP_FRAME_WARP -ne $warp -or $e.LARP_REFLEX -ne $reflex -or $e.LARP_FRAME_GENERATION -ne $fg -or $e.LARP_FRAME_GENERATOR -ne $gen -or $e.LARP_UPSCALER -ne $up -or $e.LARP_FRAME_RATE -ne '40' -or $e.LARP_UPSCALER_SCALE -ne '0.6666666666666666' -or [bool]$e.LARP_XESS_FG -ne ($gen -eq 'xess' -and $fg -eq '2x')) {throw "Plano inválido $txt"}
      $cases++
     }
    }
   }
  }
 }
}
"Combinações conferidas $cases"

