$d=(Resolve-Path "$PSScriptRoot/../02-pso").Path
. "$d/env.ps1"
$w=$PSScriptRoot
$env:TMP=$env:TEMP="$w/temp"
Set-Location $w
foreach($line in Get-Content "$d/SHA256SUMS.txt"){$h,$f=$line -split '  ',2;if((Get-FileHash -LiteralPath "$d/$f").Hash -ne $h){throw $f}}
'checked manifest'
Invoke-Expression ((Get-Content "$d/checks.ps1" -Raw).Replace('. "$PSScriptRoot/env.ps1"','').Replace('$w/target','$d/target').Replace("Invoke-CpuChecks 'catalog-f02flags'",'Get-ChildItem "$env:S32_FIXTURE/selected-*.txt" | Rename-Item -NewName { "first-"+$_.Name }
Invoke-CpuChecks ''catalog-f02flags'''))
if(@(Get-ChildItem "$env:S32_FIXTURE/selected-*.txt").Count -ne 21){throw 'missing files'}
