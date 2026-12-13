$d=(Resolve-Path "$PSScriptRoot/../02-pso-r2").Path
. "$d/env.ps1"
$w=$PSScriptRoot
$env:TMP=$env:TEMP="$w/temp"
Set-Location $w
if((Get-Date) -gt [datetime]'2026-12-13T09:45:00'){throw 'window'}
$exe="$d/bench-34-target/debug/bench-34.exe"
$signedDelta="$d/temp/resident-34-delta.s3"
$cacheRoot="$w/temp/bench34-audit"
if(Test-Path $cacheRoot){throw 'already exists'}
$source=Get-Content "$d/scripts/run_bench34.ps1" -Raw
Invoke-Expression $source.Substring($source.IndexOf('Add-Type'),$source.IndexOf('# 1. Build')-$source.IndexOf('Add-Type'))
$code=$source.Substring($source.IndexOf('New-Item -ItemType Directory -Force "$cacheRoot/shaders"'),$source.IndexOf('$p1 = Run-Pass')-$source.IndexOf('New-Item -ItemType Directory -Force "$cacheRoot/shaders"'))
Invoke-Expression ($code.Replace('$w/temp/seed32-catalog','$d/temp/seed32-catalog').Replace('$w/src/target','$d/src/target'))
foreach($label in 'fresh','warm1','warm2'){Run-Pass $label 120}
