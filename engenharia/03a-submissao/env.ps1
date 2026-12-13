$ErrorActionPreference='Stop'
$w=$PSScriptRoot
Set-Location "$w/src"
(Get-Process -Id $PID).PriorityClass='Idle'
$env:TMP=$env:TEMP="$w/temp"
$env:CARGO_HOME='S:/Sant-VI-dev/vodka-20261210/cargo-home'
$env:CARGO_TARGET_DIR="$w/target"
$env:CARGO_BUILD_JOBS=$env:RAYON_NUM_THREADS=$env:NUM_JOBS='1'
$env:PATH='C:/Users/joaop/.rustup/toolchains/1.98.1-x86_64-pc-windows-msvc/bin;'+$env:PATH
foreach($k in [Environment]::GetEnvironmentVariables().Keys){if($k -match '^(LARP_|SANT_|CLANCY_|DARNER_)'){[Environment]::SetEnvironmentVariable($k,$null,'Process')}}
$env:LARP_NVPROFILE_READONLY='1'
$env:VODKA_BUILD_ID="sant-03a-$(git rev-parse HEAD)"
function Assert-FreeQueue {
 $q='C:/ReC-relatorios/_work/orq'
 if((Test-Path "$q/pausa-fila.txt") -or (Test-Path "$q/lock-pesado.txt") -or (Get-ChildItem "$q/fila-ng-c1" -File -ErrorAction SilentlyContinue) -or (Get-Process cargo,rustc,vodka,larp,clancy,leonida,sant-vi-ng*,game_scarlett_master -ErrorAction SilentlyContinue)){throw 'Fila ocupada'}
}
Assert-FreeQueue

