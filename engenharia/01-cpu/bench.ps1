. "$PSScriptRoot/env.ps1"
Set-Location $w
python -B gen.py
if($LASTEXITCODE){throw 'generator'}
rustc --edition 2024 -C opt-level=3 -C codegen-units=1 temp/driver.rs -o temp/cpu.exe *> logs/bench-build.log
if($LASTEXITCODE){Get-Content logs/bench-build.log -First 28;throw 'rustc'}
Assert-FreeQueue
foreach($option in 'absent','0','1','on','fold64','invalid'){
 $env:LARP_VIEW_STRIPES=if($option -eq 'absent'){$null}else{$option}
 $wanted=if($option -in '1','on'){'64'}elseif($option -eq 'fold64'){'fold64'}else{'single'}
 & "$w/temp/cpu.exe" $wanted *> "$w/logs/flag-$option.log"
 if($LASTEXITCODE){throw $option}
}
$env:LARP_VIEW_STRIPES=$null
foreach($v in '0','1'){
 Assert-FreeQueue
 $env:LARP_S01_FEED=$v
 & "$w/temp/cpu.exe" > "$w/evidence/raw-$v.csv" 2> "$w/logs/bench-$v.log"
 if($LASTEXITCODE){Get-Content "logs/bench-$v.log" -Tail 12;throw 'bench'}
 Get-Content "logs/bench-$v.log" -Tail 2
}
