. "$PSScriptRoot\..\reflex2-fg-pacing\env.ps1"
$w=$PSScriptRoot
$env:SANT_DLSSQ_BASE='7cb5b2d90ce41f95784d81a84898d3ce90ef4e5f'
$env:CARGO_BUILD_JOBS='4'
$env:TEMP=$env:TMP="$w\temp"
[void][IO.Directory]::CreateDirectory($env:TEMP)
(Get-Process -Id $PID).PriorityClass='BelowNormal'
