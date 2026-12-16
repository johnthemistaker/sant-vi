. "$PSScriptRoot\..\vram-s\env.ps1"
$v=$PSScriptRoot
$env:SANT_WAVE1_BASE="bff2f56059ff8acf1b2131ad4d9c686aecc11186"
$env:CARGO_BUILD_JOBS='1'
(Get-Process -Id $PID).PriorityClass='Idle'
$r=(Get-Location).Path
