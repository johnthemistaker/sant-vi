. "$PSScriptRoot/env.ps1"
Set-Location $w
rustc --edition 2024 -O -C codegen-units=1 writers.rs -o temp/writers.exe *> logs/writers-build.log
if($LASTEXITCODE){Get-Content logs/writers-build.log;throw 'compiler'}
& ./temp/writers.exe > evidence/writers.csv
if($LASTEXITCODE){throw 'writer proof'}
