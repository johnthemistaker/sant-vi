$ErrorActionPreference='Stop'
$lab='S:/Sant-VI-dev/fase3-20261212'
$w=$PSScriptRoot
Set-Location "$lab/p0"
$me=Get-Process -Id $PID
$me.PriorityClass='Idle'
$me.ProcessorAffinity=[intptr]3
foreach($k in [Environment]::GetEnvironmentVariables().Keys){if($k -match '^(LARP_|SANT_|CLANCY_|DARNER_)'){[Environment]::SetEnvironmentVariable($k,$null,'Process')}}
$env:TEMP=$env:TMP="$w/temp"
$env:LARP_NVPROFILE_READONLY='1'
$env:CARGO_HOME='S:/Sant-VI-dev/vodka-20261210/cargo-home'
$env:PATH='C:/Users/joaop/.cargo/bin;'+$env:PATH
$env:CARGO_TARGET_DIR="$w/target"
$env:RAYON_NUM_THREADS=$env:CARGO_BUILD_JOBS='1'
$env:VODKA_BUILD_ID="sant-32-$(git rev-parse HEAD)"

