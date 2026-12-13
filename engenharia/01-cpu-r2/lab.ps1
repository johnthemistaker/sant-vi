. "$PSScriptRoot/env.ps1"
Set-Location "$w/lab"
if((git rev-parse HEAD) -ne 'e45eed76d986e9ba9c02b23d265d07e1f5ff79c6' -or (git status --porcelain)){throw 'lab checkout'}
$env:VODKA_BUILD_ID="sant-01-lab-$(git rev-parse HEAD)"
$env:CARGO_TARGET_DIR="$w/lab-target"
$env:CARGO_PROFILE_DEV_DEBUG='0'
(Get-Process -Id $PID).ProcessorAffinity=[intptr]5
Assert-FreeQueue
cargo test --offline --locked -j1 -p larp-gpu --lib --no-run *> "$w/logs/lab-build.log"
if($LASTEXITCODE){Get-Content "$w/logs/lab-build.log" -Tail 40;throw 'lab'}
$runner=Get-ChildItem "$w/lab-target/debug/deps/larp_gpu-*.exe"
if(@($runner).Count -ne 1){throw 'lab runner'}
foreach($opt in '0','1'){
 Assert-FreeQueue
 $env:LARP_S01_FEED=$env:LARP_S01_SLOT_BITS=$opt
 $env:LARP_VIEW_STRIPES=if($opt -eq '1'){'fold64'}else{'0'}
 & $runner.FullName --test-threads=1 s01_ *> "$w/logs/lab-$opt.log"
 if($LASTEXITCODE){Get-Content "$w/logs/lab-$opt.log";throw 'lab tests'}
 Get-Content "$w/logs/lab-$opt.log" -Tail 3
}
