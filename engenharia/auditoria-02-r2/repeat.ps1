$d=(Resolve-Path "$PSScriptRoot/../02-pso-r2").Path
. "$d/env.ps1"
$w=$PSScriptRoot
$env:TMP=$env:TEMP="$w/temp"
Set-Location $w
foreach($line in Get-Content "$d/SHA256SUMS.txt"){$h,$f=$line -split '  ',2;if((Get-FileHash -LiteralPath "$d/$f").Hash -ne $h){throw $f}}
'checked manifest'
$c=(Get-Content "$d/checks.ps1"|Where-Object {$_ -notmatch 'Remove-Item -Force'}) -join [Environment]::NewLine
Invoke-Expression ($c.Replace('. "$PSScriptRoot/env.ps1"','').Replace('$w/target','$d/target').Replace('$w/data/','$d/data/'))
foreach($n in 'offline-plan','seed32'){if((Get-FileHash "$w/evidence/rust-prewarm-$n.tsv").Hash -ne (Get-FileHash "$d/evidence/rust-prewarm-$n.tsv").Hash){throw $n}}
'export identical'
