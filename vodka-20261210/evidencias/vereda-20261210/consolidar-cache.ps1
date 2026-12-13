#Requires -Version 7.5
$ErrorActionPreference='Stop'
$lab='C:\Sant-VI-dev\vodka-20261210'
$reports=$PSScriptRoot
$mirror='S:\Sant-VI-dev\vodka-20261210\partida-vodka.ps1'
. 'C:/Users/joaop/Projetos/Lancador/procedimento.ps1'
Confirmar-PCDisponivel
$before=(Get-Volume -DriveLetter C).SizeRemaining
python -I -X utf8 "$reports/comparar-cache.py" $reports
if($LASTEXITCODE){throw 'Comparação/rollback falhou'}
$cmp=Get-Content -LiteralPath "$reports/cache-comparacao.json" -Raw | ConvertFrom-Json
$runner="$lab\partida-vodka.ps1"
foreach($pair in @(@($runner,'partida-vodka-c-antes.ps1'),@($mirror,'partida-vodka-s-antes.ps1'))){
    Copy-Item -LiteralPath $pair[0] -Destination (Join-Path $reports $pair[1])
    $text=[IO.File]::ReadAllText($pair[0])
    $old='$runtimeCache = Join-Path $instance ''cache'''
    if(!$text.Contains($old)){throw 'Rota privada inesperada'}
    [IO.File]::WriteAllText($pair[0],$text.Replace($old,'$runtimeCache = Join-Path $lab ''instancias/B-sonda/cache'''))
}
foreach($arm in 'A-original','B-sonda') {
    $planned=& $runner -Braco $arm -Perfil desempenho | ConvertFrom-Json
    if($planned.environment.LARP_CACHE_DIR -ne $cmp.b){throw 'Rota de cache divergiu'}
    $planned | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath "$reports/cache-plano-$arm.json" -Encoding utf8
}
$remove=[IO.Path]::GetFullPath("$lab\instancias\A-original\cache")
if($remove -cne $cmp.a -or $remove -eq $cmp.b){throw 'Destino de remoção incorreto'}
Confirmar-PCDisponivel
Confirmar-Caminho $remove
Confirmar-Arvore $remove
Remove-Item -LiteralPath $remove -Recurse -Force
if(Test-Path -LiteralPath $remove){throw 'Cache duplicado ainda presente'}
[ordered]@{removed_a_bytes=$cmp.a_bytes;equal_bytes=$cmp.equal_bytes;rollback_bytes=$cmp.rollback_bytes;
    free_c_before=$before;free_c_after=(Get-Volume -DriveLetter C).SizeRemaining;
    shared_path=$cmp.b;rollback="$reports/cache-A-exclusivos.zip"} |
    ConvertTo-Json | Tee-Object -FilePath "$reports/cache-liberacao.json"
exit 0

