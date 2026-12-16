[CmdletBinding()]
param([string]$Mode)
$ErrorActionPreference='Stop'
$launch='C:\Users\joaop\Projetos\Lancador'
$fixture=Get-Content 'C:\Users\joaop\Projetos\Sant-VI\forks\sant-vi-next\data\7952987A\settings.ini' -Raw
switch($Mode){
 'rr' {$fixture=$fixture.Replace('ray_reconstruction = off','ray_reconstruction = on')}
 'warp' {$fixture=$fixture.Replace('frame_warp = off','frame_warp = on')}
 'dlss2' {$fixture=$fixture.Replace('frame_generation = off','frame_generation = 2x')}
 'dlss3' {$fixture=$fixture.Replace('frame_generation = off','frame_generation = 3x')}
 'dlss4rr' {$fixture=$fixture.Replace('frame_generation = off','frame_generation = 4x').Replace('ray_reconstruction = off','ray_reconstruction = on')}
 'intelrr' {$fixture=$fixture.Replace('frame_generator = dlss','frame_generator = xess').Replace('frame_generation = off','frame_generation = 2x').Replace('ray_reconstruction = off','ray_reconstruction = on')}
 default {throw 'invalid mode'}
}
$src=Get-Content "$launch\jogar-sant-vi-next.ps1" -Raw
if(!$src.Contains('$iniTexto = Get-Content -LiteralPath $settings -Raw')){throw 'fixture injection failed'}
$src=$src.Replace('$iniTexto = Get-Content -LiteralPath $settings -Raw','$iniTexto = $fixture').Replace('$PSScriptRoot','$launch')
& ([scriptblock]::Create($src)) -Config 'C:\Sant-VI-dev\Sant-VI-Next\suporte\build.json' -Seco
