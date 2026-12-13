$d=(Resolve-Path "$PSScriptRoot/../01-cpu-r2").Path
. "$d/env.ps1"
Set-Location $d
$w=$PSScriptRoot
$env:TEMP=$env:TMP="$w/temp"
Invoke-Expression ((Get-Content checks.ps1 -Raw).Replace('. "$PSScriptRoot/env.ps1"','').Replace('$w/target','$d/target'))
& (Get-Item target/release/deps/larp_hle-*.exe).FullName settings:: firstperson:: --test-threads=1
if($LASTEXITCODE){throw 'ui'}
& (Get-Item target/release/deps/launcher_settings_test-*.exe).FullName --test-threads=1
if($LASTEXITCODE){throw 'launcher'}
$runner=Get-Item lab-target/debug/deps/larp_gpu-*.exe
Invoke-Expression ('foreach($opt'+(Get-Content lab.ps1 -Raw).Split('foreach($opt')[1])
