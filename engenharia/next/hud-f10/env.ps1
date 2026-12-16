. "$PSScriptRoot\..\onda1c\env.ps1"
$w=$PSScriptRoot
$env:SANT_HUD_BASE='ea02f1b65628728b73da058d0586321804bf81a0'
$env:CARGO_BUILD_JOBS='4'
$env:TEMP=$env:TMP="$w\temp"
[void][IO.Directory]::CreateDirectory($env:TEMP)
(Get-Process -Id $PID).PriorityClass='BelowNormal'
