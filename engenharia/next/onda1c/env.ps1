. "$PSScriptRoot\..\vram-s\env.ps1"
$v=$PSScriptRoot
$env:SANT_WAVE1_BASE="bff2f56059ff8acf1b2131ad4d9c686aecc11186"
$env:CARGO_BUILD_JOBS='1'
(Get-Process -Id $PID).PriorityClass='Idle'
$r=(Get-Location).Path

$env:SANT_WAVE1C_BASE="04982b546388b15bc5ca16c11e41bfb490541210"
