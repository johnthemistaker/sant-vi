param([ValidateSet('all','test','release','check')][string]$Stage='all')
. "$PSScriptRoot/fixture.ps1"
$rev=git rev-parse --short HEAD
if(git status --porcelain){throw 'uncommitted'}
$dest=New-Item -ItemType Directory "$w/bin/$rev" -Force
$test="$dest/runner.exe"
function Invoke-CheckCPU([string[]]$Cases){
 $report=& $test --test-threads=1 @Cases 2>&1
 $rc=$LASTEXITCODE
 $report | Add-Content -LiteralPath $log
 if($rc -or !($report -match 'test result: ok\. [1-9]')){$report|Select-Object -Last 14;throw 'CPU tests failed'}
 $report|Where-Object {$_ -match 'test result:|S31 catalog'}
}
if($Stage -in 'all','test'){
 cargo test --locked --offline -j1 --release -p larp-gpu --lib --no-run *> "$w/logs/test-$rev.log"
 if($LASTEXITCODE){Get-Content "$w/logs/test-$rev.log" -Tail 50;throw 'compiler'}
 Copy-Item "$w/target/release/deps/larp_gpu-9bba2b304d25d2a9.exe" $test
}
if($Stage -ne 'release'){
 $log="$w/logs/checks-$rev.log"
 "Build $env:VODKA_BUILD_ID" | Set-Content $log
 foreach($v in '0','1'){
  $env:LARP_S31_WATCH_BATCH=$env:LARP_S31_COPY_ISLANDS=$env:LARP_S31_REFILL=$env:LARP_S31_FIT=$v
  "Mode $v"|Add-Content $log
  Invoke-CheckCPU @('--nocapture','s31_','list::thin::','heapfeed::','host::copy_span_tests','host::copy_stream','pipeline::make::feedback','pipeline::make::resident','pipeline::make::tests','watch::sweep::','heaps::tests::')
 }
 Invoke-CheckCPU @('--ignored','--nocapture','s31_catalog')
 Invoke-CheckCPU @('--ignored','--nocapture','s31_filter_bench','s31_copy_bench')
}
if($Stage -in 'all','release'){
 . "$PSScriptRoot/env.ps1"
 cargo build --release --locked --offline -j1 -p larp --bin vodka *> "$w/logs/release-$rev.log"
 if($LASTEXITCODE){Get-Content "$w/logs/release-$rev.log" -Tail 50;throw 'build'}
 Copy-Item "$w/target/release/vodka.exe","$w/target/release/vodka.d" $dest.FullName
 Copy-Item "$lab/p0/target/shader-replace" "$dest/shader-replace" -Recurse
 Get-FileHash "$dest/vodka.exe"
}
