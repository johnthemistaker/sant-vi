. 'S:\Sant-VI-dev\engenharia\next\dlss-quality\env.ps1'
Set-Location C:\Sant-VI-dev\p30\a
$env:CARGO_TARGET_DIR="C:\Sant-VI-dev\p30\a\target"
$env:VODKA_BUILD_ID="sant-next-$(git rev-parse HEAD)"
$env:TEMP=$env:TMP="C:\Sant-VI-dev\p30\temp-a"
[void][IO.Directory]::CreateDirectory($env:TEMP)
$env:CARGO_PROFILE_DEV_DEBUG='0'
$env:SANT_P30_BASE="f72e1d67eeed1293cc0e14d2860df937753902bc"
