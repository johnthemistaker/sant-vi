param([Parameter(Mandatory)][string]$Test,[Parameter(Mandatory)][string]$Tag)
$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
if($Tag -notmatch '^[0-9a-z-]+$' -or (Split-Path $Test -Leaf) -ne 'test-p0.exe'){throw 'Only the test runner'}
$me=Get-Process -Id $PID
$me.PriorityClass='BelowNormal'
$me.ProcessorAffinity=[intptr]3
$env:TEMP=$env:TMP="$lab/temp"
$env:LARP_NVPROFILE_READONLY='1'
$before=(Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin').Hash -join ','
$log="$lab/logs/checks-$Tag.log"
if(Test-Path $log){throw 'Use a new tag'}
function Invoke-CpuSant([string[]]$Cases){
 $rows=& $Test --test-threads=1 @Cases 2>&1
 $rc=$LASTEXITCODE
 $rows|Add-Content -LiteralPath $log -Encoding utf8NoBOM
 if($rc -or !($rows -match 'test result: ok\. [1-9]')){$rows|Select-Object -Last 16;throw "test failed $Cases"}
 $rows|Where-Object {$_ -match 'test result:|S3_CATALOG'}
}
foreach($arm in 0,1){
 $env:LARP_S3_WATCH_SWEEP=$env:LARP_S3_COPY_ORDER=$env:LARP_S3_FEED_INDEX=$env:LARP_S3_BIND_RUNS="$arm"
 "MODE $arm" |Add-Content $log
 Invoke-CpuSant @('list::thin::','heapfeed::','host::copy_span_tests','host::copy_stream','pipeline::make::feedback','pipeline::make::resident','pipeline::make::tests','watch::sweep::')
}
Invoke-CpuSant @('--ignored','--nocapture','s3_component_bench','s3_binding_bench','s3_watch_bench')
$env:SANT_S3_COPY_SIZES="$lab/offline-plan/copies.txt"
foreach($rep in 1..6){
 foreach($m in @((1-$rep%2),($rep%2))){
  $env:LARP_S3_COPY_ORDER="$m"
  "PAIR $rep $m"|Add-Content $log
  Invoke-CpuSant @('--ignored','--nocapture','--exact','host::copy_stream::s3_copy_tests::s3_copy_trace')
 }
}
$fixture=New-Item -ItemType Directory -Path "$lab/temp/$Tag/offline-plan" -Force
$epoch=(Get-Content "$lab/offline-plan/epoch.txt" -Raw).Trim()
foreach($file in 'created-shaders.bin','created-pipelines.bin','resident.s3',"s3-cost-$epoch.txt"){
 $origin="$lab/offline-plan/$file"
 $dest=Join-Path $fixture.FullName $file
 if(Test-Path $dest){throw 'existing fixture'}
 Copy-Item -LiteralPath $origin -Destination $dest
 if((Get-FileHash $dest).Hash -ne (Get-FileHash $origin).Hash){throw $file}
}
$env:SANT_S3_FIXTURE=$fixture.FullName
$env:LARP_S3_PLAN=Join-Path $fixture.FullName 'resident.s3'
$env:LARP_S3_COST_EPOCH=$epoch
$env:LARP_S3_FAMILIES='1'
Invoke-CpuSant @('--ignored','--nocapture','--exact','pipeline::make::feedback::s3_private_catalog')
if($before -ne ((Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin').Hash -join ',')){throw 'DRS changed'}
"DRS $before"|Add-Content $log
