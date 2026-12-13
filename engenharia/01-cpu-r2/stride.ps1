. "$PSScriptRoot/env.ps1"
Set-Location $w
(Get-Process -Id $PID).ProcessorAffinity=[intptr]21
python -B stride.py --generate
if($LASTEXITCODE){throw 'stride generator'}
rustc --edition 2024 -C opt-level=3 -C codegen-units=1 temp/stride.rs -o temp/stride.exe *> logs/stride-build.log
if($LASTEXITCODE){Get-Content logs/stride-build.log -Tail 18;throw 'rustc'}
Assert-FreeQueue
& "$w/temp/stride.exe" > evidence/stride.csv 2> logs/stride.log
if($LASTEXITCODE){throw 'stride benchmark'}
python -B stride.py
if($LASTEXITCODE){throw 'stride summary'}
