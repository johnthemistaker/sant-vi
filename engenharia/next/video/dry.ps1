$ErrorActionPreference='Stop'
$root='C:\Users\joaop\Projetos\Lancador'
$d='C:\Sant-VI-dev\Sant-VI-Next'
Set-Location $root
$cases=@(
    @{name='default';args=@('-Script','.\jogar-versao.ps1','-Versao','sant-vi-next')},
    @{name='native';args=@('-Script','.\jogar-sant-vi-next.ps1','-Config',"$d\suporte\build.json")},
    @{name='xefg';args=@('-Script','.\jogar-versao.ps1','-Versao','sant-vi-next','-IntelXeFG','2')},
    @{name='intel';args=@('-Script','.\jogar-versao.ps1','-Versao','sant-vi-next','-IntelXeFG','2','-IntelXeSS')}
)
foreach($c in $cases){
 $params=$c.args
 $text=(& pwsh -NoProfile -File .\executar-procedimento.ps1 @params -Console series-x -Seco) -join [Environment]::NewLine
 if($LASTEXITCODE){throw "despacho $($c.name) $text"}
 $plan=$text.Substring($text.IndexOf('{'))|ConvertFrom-Json -AsHashtable
 if($plan.build -cne 'b25b87edaec84346f5cc3566d2e61390d630cae5' -or !$plan.cacheShadersPreparado -or !$plan.manifestoAnteriorEncontrado -or $plan.save -ine 'C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\data\7952987A\saves' -or $plan.options.LARP_CACHE_DIR -ine "$d\partida\cache"){throw 'cache/save'}
 $plan|ConvertTo-Json -Depth 10 |Set-Content "$PSScriptRoot\dry-$($c.name).json"
 "$($c.name): $($plan.options.LARP_UPSCALER) $($plan.options.LARP_FRAME_GENERATOR) $($plan.options.LARP_FRAME_GENERATION) RR=$($plan.options.LARP_RR) reflex=$($plan.options.LARP_REFLEX) warp=$($plan.options.LARP_FRAME_WARP) XeFG=$($plan.options.LARP_XESS_FG) hot=$($plan.cacheShadersPreparado)"
}
& "$d\Jogar Sant-VI Next.cmd" --dry-run > "$PSScriptRoot\standalone.json"
if ($LASTEXITCODE -or (Get-Content "$PSScriptRoot\standalone.json" -Raw|ConvertFrom-Json).cold){throw 'cold'}
'Standalone dry-run OK, cache prepared'
