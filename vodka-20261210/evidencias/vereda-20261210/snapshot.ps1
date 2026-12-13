param([string]$Out)
$ErrorActionPreference='Stop'
$launcher='C:/Users/joaop/Projetos/Lancador'
$vodka='C:/Users/joaop/Projetos/Sant-VI/forks/vodka-0.4.15'
$saves='C:/Users/joaop/Projetos/CNF-v1.2.4/Larp-teste/data/7952987A/saves'
$idx=Get-Content -LiteralPath "$launcher/galeria-compartilhada.json" -Raw | ConvertFrom-Json
$paths=foreach($p in $idx.pastas){if(Test-Path -LiteralPath $p){Get-ChildItem -LiteralPath $p -File -Force | Where-Object Name -CMatch '^GA(?:411|811)_\d+$'}}
$paths+=@(Get-ChildItem -LiteralPath $saves -Recurse -File)
$paths+=@(Get-Item "$vodka/bin/vodka.exe","$vodka/data/7952987A/settings.ini")
$h=@($paths|Sort-Object FullName|ForEach-Object{[pscustomobject]@{Path=$_.FullName;SHA256=(Get-FileHash -LiteralPath $_.FullName).Hash}})
$cache=@(Get-ChildItem -LiteralPath "$vodka/cache" -Recurse -File | Sort-Object FullName | Select-Object FullName,Length,@{n='Modified';e={$_.LastWriteTimeUtc.Ticks}})
[ordered]@{hashes=$h;cache=$cache} | ConvertTo-Json -Depth 5 -Compress | Set-Content -LiteralPath $Out -Encoding utf8

