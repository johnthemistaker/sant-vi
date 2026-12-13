#Requires -Version 7.5
$ErrorActionPreference='Stop'
. 'C:\Users\joaop\Projetos\Lancador\procedimento.ps1'
Confirmar-PCDisponivel
$hdd='S:\Sant-VI-dev\vodka-20261210'
$ssd='C:\Sant-VI-dev\vodka-20261210'
$archive='S:\Backup-Sant-VI\20261210\vodka-instancias-HDD-sem-cache'
$official='C:\Users\joaop\Projetos\Sant-VI\forks\vodka-0.4.15'
$saveTarget='C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\data\7952987A\saves'
$source = "$PSScriptRoot\partida-vodka-ssd.ps1"
$runner = "$ssd\partida-vodka.ps1"
Confirmar-Caminho $source
Confirmar-Caminho $runner
Copy-Item -LiteralPath $source -Destination $runner
foreach($arm in 'A-original','B-sonda') {
    $profile = if($arm -eq 'B-sonda'){'diagnostico'}else{'desempenho'}
    $plan = & $runner -Braco $arm -Perfil $profile | ConvertFrom-Json
    $expected="$ssd\instancias\$arm"
    foreach($p in $plan.binary,$plan.environment.LARP_CACHE_DIR,$plan.environment.LARP_DATA_DIR,$plan.environment.TEMP,$plan.environment.TMP,$plan.environment.LARP_SHADER_REPLACE) {
        if(!$p.StartsWith($expected + '\',[StringComparison]::OrdinalIgnoreCase)){throw "Caminho de execução fora do SSD: $p"}
    }
    foreach($family in 'shaders','pipelines','dstorage') {
        $path = Join-Path $plan.environment.LARP_CACHE_DIR $family
        if (!(Get-ChildItem -LiteralPath $path -Force | Select-Object -First 1)){throw "Cache vazio: $path"}
    }
    if($plan.environment.LARP_FRAME_GENERATION -cne 'off' -or $plan.environment.LARP_DLSS_PRESET -cne 'M' -or $plan.environment.LARP_UPSCALER_SCALE -cne 'quality' -or ($plan.args -notcontains '2800')) {throw "Configuração divergiu: $arm"}
    if($arm -eq 'B-sonda' -and ($plan.environment.LARP_MEM_LOG -cne '1' -or $plan.environment.LARP_TEXHEAP_DETAIL -cne '1' -or $plan.environment.LARP_CARD_TIMES -cne '1')){throw 'Instrumentação não configurada'}
    $plan | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath "$PSScriptRoot/plano-ssd-$arm.json" -Encoding utf8
}
if((Hash-Arquivo "$official\bin\vodka.exe") -cne '5D7F415B2933959000E3BB770FF28A224E29A722F0960BCFF1AC74A4D5738ED0'){throw 'EXE de uso divergiu'}
$save = Get-Item -LiteralPath "$official\data\7952987A\saves" -Force
if($save.LinkType -ne 'Junction' -or $save.ResolveLinkTarget($true).FullName -ine $saveTarget){throw 'Junção de saves divergente'}
$private = "$hdd\instancias"
Confirmar-Caminho $private
Confirmar-Caminho $archive
if(Test-Path -LiteralPath $archive){throw "Destino já existe: $archive"}
Confirmar-Arvore $private
foreach($arm in 'A-original','B-sonda') {
    $cache = "$private\$arm\cache"
    if (([IO.Path]::GetFullPath($cache)) -cne $cache -or !$cache.StartsWith($private+'\',[StringComparison]::OrdinalIgnoreCase)){throw 'Cache fora do destino autorizado'}
    Remove-Item -LiteralPath $cache -Recurse -Force
    if(Test-Path -LiteralPath $cache){throw "Cache ainda presente: $cache"}
    Write-Host "Removido cache privado de HDD: $cache"
}
[void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($archive))
[IO.Directory]::Move($private,$archive)
Copy-Item -LiteralPath $source -Destination "$hdd\partida-vodka.ps1" -Force
$today=@(Import-Csv -LiteralPath "$PSScriptRoot\driver-antes.csv" | Where-Object old -eq False)
$valid=@(foreach($row in $today){
    $current=Get-Item -LiteralPath $row.path -Force -ErrorAction SilentlyContinue
    [pscustomobject]@{path=$row.path;bytes=[long]$row.bytes;intacto=($null -ne $current -and $current.Length -eq [long]$row.bytes -and $current.LastWriteTimeUtc.Ticks -eq [long]$row.ticks)}
})
$valid|Export-Csv -LiteralPath "$PSScriptRoot\driver-conferencia-final.csv" -Encoding utf8
$data=[ordered]@{
  c_free=(Get-Volume -DriveLetter C).SizeRemaining
  s_free=(Get-Volume -DriveLetter S).SizeRemaining
  hdd_backup=$archive
  save_link=$save.FullName
  save_target=$save.ResolveLinkTarget($true).FullName
  driver_today=$valid.Count
  driver_today_bytes=($valid|Measure-Object bytes -Sum).Sum
  driver_today_changed=@($valid|Where-Object {-not $_.intacto}).Count
}
$data | ConvertTo-Json | Set-Content -LiteralPath "$PSScriptRoot\conferencia-final.json" -Encoding utf8
$data | ConvertTo-Json
exit 0

