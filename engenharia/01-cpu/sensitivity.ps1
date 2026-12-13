. "$PSScriptRoot/env.ps1"
Set-Location $w
python -B sensitivity.py
if($LASTEXITCODE){throw 'sensitivity'}
rustc --edition 2024 -C opt-level=3 -C codegen-units=1 temp/alternate.rs -o temp/alt.exe *> logs/alternate-build.log
if($LASTEXITCODE){Get-Content logs/alternate-build.log -Head 24;throw 'compiler'}
Assert-FreeQueue
$env:LARP_S01_FEED='0'
& ./temp/alt.exe > evidence/alternate.csv 2> logs/alternate.log
if($LASTEXITCODE){Get-Content logs/alternate.log;throw 'alternate'}
