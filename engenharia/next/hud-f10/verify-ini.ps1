$ErrorActionPreference='Stop'
$l='C:\Users\joaop\Projetos\Lancador'
. "$l\video-next.ps1"
$log=Get-Content "$PSScriptRoot\logs\ini.log" -Raw
$path=([regex]::Match($log,'F9/F10 round-trip: ([^\r\n]+)')).Groups[1].Value
$text=Get-Content -LiteralPath $path -Raw
$video=Ler-OpcoesVideoNext $text
$expected=@{LARP_UPSCALER='xess';LARP_FRAME_GENERATOR='dlss';LARP_FRAME_GENERATION='3x';LARP_REFLEX='on';LARP_FRAME_WARP='off';LARP_FRAME_RATE='40';LARP_RR='off';LARP_RESOLUTION='2560x1440';LARP_UPSCALER_SCALE='0.6666666666666666'}
foreach($k in $expected.Keys){if($video[$k] -cne $expected[$k]){throw "F10 value: $k"}}
foreach($pair in @('dlss,off','dlss,2x','dlss,3x','dlss,4x','xess,off','xess,2x')){
 $gen,$factor=$pair.Split(',')
 $ini="[picture]"+[environment]::NewLine+"upscaler = dlss"+[environment]::NewLine+"frame_generator = $gen"+[environment]::NewLine+"frame_generation = $factor"
 $actual=Ler-OpcoesVideoNext $ini
 if($actual.LARP_FRAME_GENERATOR -ne $gen -or $actual.LARP_FRAME_GENERATION -ne $factor){throw "combination $pair"}
 if([bool]$actual.LARP_XESS_FG -ne ($gen -eq 'xess' -and $factor -eq '2x')){throw "XeFG $pair"}
}
foreach($pair in @('frame_generator=xess|frame_generation=3x','upscaler=xess|ray_reconstruction=on','upscaler=off|frame_generation=2x','frame_warp=on|reflex=off','frame_warp=on|upscaler=xess')){
 $failed=$false
 try { $null=Ler-OpcoesVideoNext (('[picture]|'+$pair).Replace('|',[environment]::NewLine)) } catch {$failed=$true}
 if(!$failed){throw "unexpected compatibility $pair"}
}
$planned=Get-Content "$PSScriptRoot\logs\planned.json" -Raw |ConvertFrom-Json -AsHashtable
$actual=$planned.launchOptions
$previous=Get-Content "$PSScriptRoot\before.json" -Raw |ConvertFrom-Json -AsHashtable
foreach($key in $previous.options.Keys){
 if($actual.Contains($key)){
  if($previous.options[$key] -cne $actual[$key]){throw "changed $key"}
 } elseif($key -notin 'LARP_UPSCALER','LARP_FRAME_GENERATION','LARP_FRAME_GENERATOR','LARP_REFLEX','LARP_FRAME_WARP','LARP_FRAME_WARP_WITH_FG','LARP_FRAME_RATE','LARP_RESOLUTION','LARP_RR','LARP_XESS_FG','LARP_UPSCALER_SCALE'){throw "missing $key"}
}
'PASS: F10 to launcher, 9 settings; 6 valid and 5 invalid combinations; original profile and runtime options.'
