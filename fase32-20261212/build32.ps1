param([ValidateSet('all','check','release','test')][string]$Stage='all')
. "$PSScriptRoot/env.ps1"
$rev=git rev-parse --short HEAD
if(git status --porcelain){throw 'dirty'}
if(Get-Process cargo,rustc -ErrorAction SilentlyContinue){throw 'build in progress'}
$dest=New-Item -ItemType Directory "$w/bin/$rev" -Force
$test="$dest/runner.exe"
$drs=(Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin').Hash -join ','
function Invoke-SantCpuCase([string[]]$Cases){
 $report=& $test --test-threads=1 @Cases 2>&1
 $rc=$LASTEXITCODE
 $report | Add-Content -LiteralPath $log
 if($rc -or !($report -match 'test result: ok\. [1-9]')){$report|Select-Object -Last 28;throw 'CPU tests failed'}
 $report|Where-Object {$_ -match 'test result:|S32 SELECT|S32_EMPTY'}
}
if($Stage -in 'all','test'){
 cargo test --locked --offline -j1 --release -p larp-gpu --lib --no-run *> "$w/logs/test-$rev.log"
 if($LASTEXITCODE){Get-Content "$w/logs/test-$rev.log" -Tail 30;throw 'compiler'}
 Copy-Item "$w/target/release/deps/larp_gpu-9bba2b304d25d2a9.exe" $test
}
if($Stage -ne 'release'){
 $log="$w/logs/checks-$rev.log"
 "Build $env:VODKA_BUILD_ID" | Set-Content $log
 $env:S32_FIXTURE="$w/offline-plan"
 $env:S32_CHUNKS="$w/offline-plan/chunks.txt"
 $env:LARP_S3_COPY_ORDER=$env:LARP_S3_WATCH_SWEEP='1'
 foreach($v in '0','1'){
  $env:LARP_S31_WATCH_BATCH=$env:LARP_S31_COPY_ISLANDS=$env:LARP_S31_REFILL=$env:LARP_S31_FIT=$v
  $env:LARP_S32_PIN_CACHE=$env:LARP_S32_EMPTY_BLOCK=$v
  $env:LARP_S32_FRONTIER=if($v -eq '1'){'768'}else{'0'}
  "Mode $v"|Add-Content $log
  Invoke-SantCpuCase @('--nocapture','s31_','s32_','list::thin::','heapfeed::','host::copy_span_tests','host::copy_stream','pipeline::make::feedback','pipeline::make::resident','pipeline::make::tests','watch::sweep::','heaps::tests::','overlay::')
 }
 Invoke-SantCpuCase @('--ignored','--nocapture','s32_catalog')
 Invoke-SantCpuCase @('--ignored','--nocapture','s32_pin_replay')
 if((git rev-parse --short HEAD) -ne $rev){throw 'head changed'}
}
if($Stage -in 'all','release'){
 . "$PSScriptRoot/env.ps1"
 cargo build --release --locked --offline -j1 -p larp --bin vodka *> "$w/logs/release-$rev.log"
 if($LASTEXITCODE){Get-Content "$w/logs/release-$rev.log" -Tail 32;throw 'build'}
 if((git rev-parse --short HEAD) -ne $rev -or (git status --porcelain)){throw 'head changed'}
 Copy-Item "$w/target/release/vodka.exe","$w/target/release/vodka.d" $dest.FullName
 Copy-Item "$lab/p0/target/shader-replace" "$dest/shader-replace" -Recurse
 Get-FileHash "$dest/vodka.exe"|Format-List
}
if($drs -ne ((Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin').Hash -join ',')){throw 'changed DRS'}
Write-Output "DRS $drs"
