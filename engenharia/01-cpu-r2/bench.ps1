param([switch]$FlagsOnly)
. "$PSScriptRoot/env.ps1"
Set-Location $w
(Get-Process -Id $PID).ProcessorAffinity=[intptr]21
python -B generate.py
if($LASTEXITCODE){throw 'generator'}
rustc --edition 2024 -C opt-level=3 -C codegen-units=1 temp/driver.rs -o temp/cross.exe *> logs/bench-build.log
if($LASTEXITCODE){Get-Content logs/bench-build.log -First 32;throw 'rustc'}
Assert-FreeQueue
foreach($option in 'absent','0','1','on','fold64','invalid'){
 $env:LARP_VIEW_STRIPES=if($option -eq 'absent'){$null}else{$option}
 & "$w/temp/cross.exe" $option *> "$w/logs/flag-$option.log"
 if($LASTEXITCODE){throw $option}
}
$env:LARP_VIEW_STRIPES=$null
if(!$FlagsOnly){
 Assert-FreeQueue
 Get-Date -Format o > logs/bench-time.txt
 & "$w/temp/cross.exe" > "$w/evidence/cross.csv" 2> "$w/logs/bench.log"
 if($LASTEXITCODE){Get-Content logs/bench.log -Tail 12;throw 'bench'}
 Get-Date -Format o >> logs/bench-time.txt
 python -B pairs.py
 if($LASTEXITCODE){throw 'pairs'}
}
