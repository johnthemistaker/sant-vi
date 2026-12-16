. "$PSScriptRoot\..\hud-f10\env.ps1"
$w=$PSScriptRoot
$env:SANT_R2_BASE='ea2798ccb02a42ae169e7503c2441c175df1a64c'
$env:CARGO_BUILD_JOBS='4'
$env:TEMP=$env:TMP="$w\temp"
[void][IO.Directory]::CreateDirectory($env:TEMP)
(Get-Process -Id $PID).PriorityClass='BelowNormal'
