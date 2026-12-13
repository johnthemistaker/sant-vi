. "$PSScriptRoot/env.ps1"
Set-Location $w
rustc --edition 2024 --test -O slots_bench.rs -o temp/slot-tests.exe
if($LASTEXITCODE){throw 'slots compiler'}
& ./temp/slot-tests.exe --test-threads=1 *> logs/slots-test.log
if($LASTEXITCODE){throw 'slots test'}
rustc --edition 2024 -O -C codegen-units=1 slots_bench.rs -o temp/slots.exe *> logs/slot-build.log
if($LASTEXITCODE){Get-Content logs/slot-build.log;throw 'slot bench compiler'}
& ./temp/slots.exe > evidence/slots.csv
if($LASTEXITCODE){throw 'slots benchmark'}
