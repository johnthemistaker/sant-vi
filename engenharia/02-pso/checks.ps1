. "$PSScriptRoot/env.ps1"
New-Item -ItemType Directory -Force "$w/logs","$w/temp" | Out-Null
(Get-Process -Id $PID).ProcessorAffinity=[intptr]5
$runner=(Get-ChildItem "$w/target/release/deps/larp_gpu-*.exe" | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
if(!$runner){throw 'build test first'}
$lab="S:/Sant-VI-dev/fase32-20261212"
$env:S32_FIXTURE="$w/temp/offline-plan"
$env:S32_CHUNKS="$env:S32_FIXTURE/chunks.txt"
$env:S32_DXIL="$lab/gpu-matrix/095d38c/mesh-corpus"
New-Item -ItemType Directory -Force $env:S32_FIXTURE | Out-Null
Get-ChildItem "$lab/offline-plan" -File | Where-Object Name -NotLike 'selected-*' | Copy-Item -Destination $env:S32_FIXTURE -Force
$manifest=Get-Content "$w/../baseline-0175fa2/BASELINE.json" -Raw | ConvertFrom-Json
foreach($k in $manifest.profile.psobject.Properties){[Environment]::SetEnvironmentVariable($k.Name,$k.Value,'Process')}
function Invoke-CpuChecks([string]$label,[string[]]$filters){
 Assert-FreeQueue
 $out="$w/logs/checks-$label.log"
 $ErrorActionPreference='Continue'
 & $runner --test-threads=1 --nocapture @filters *> $out
 $rc=$LASTEXITCODE
 $ErrorActionPreference='Stop'
 if($rc -or !(Select-String -Path $out -Pattern 'test result: ok. [1-9]')){Get-Content $out -Tail 30;throw $label}
 $summary=(Select-String -Path $out -Pattern 'test result:').Line | Select-Object -Last 1
 Write-Host "[$label] $summary"
}
# 1. Full Frente 02 pipeline + inherited R2 CPU regression suite
$f02Cases=@(
 's02_','pipeline::created::','pipeline::manifest::','pipeline::make::prewarm::','pipeline::make::frontier::',
 'pipeline::make::feedback','pipeline::make::resident','pipeline::make::tests','pipeline::make::',
 'pipeline::host::'
)
$r2Cases=@(
 's01_','placed_view_tests::','fenced_repeated_and_individually_timed_lists','s31_','s32_',
 'list::thin::','heapfeed::','host::sendprep::','host::copy_span_tests','host::copy_stream',
 'watch::sweep::','heaps::tests::','overlay::',
 'descriptor::stage::tests::range_filter','descriptor::host::tests::recycling','descriptor::host::tests::dynamic_slots',
 'a_pooled_block_goes_back','blocks_given_back','views_start_at_the_first_level','slots_showing_batch_tests','tablefill::layout_tests'
)
# Frente 02 default + rollback/toggle matrix
foreach($boost in '1','0'){
 foreach($prewarm in '0','preworld'){
  foreach($trace in '0','20000'){
   $env:LARP_S02_BOOST_MAKER=$boost
   $env:LARP_S02_PREWARM=$prewarm
   $env:LARP_PSO_BIND_TRACE_US=$trace
   Invoke-CpuChecks "f02-b$boost-p$prewarm-t$trace" $f02Cases
  }
 }
}
Remove-Item Env:LARP_S02_BOOST_MAKER,Env:LARP_S02_PREWARM,Env:LARP_PSO_BIND_TRACE_US -ErrorAction SilentlyContinue

# 1b. Untouched pipeline::blobs unit tests (single pass)
Invoke-CpuChecks 'blobs' @('pipeline::blobs::')

# Inherited R2 CPU regression matrix (without modifying 01-cpu-r2)
foreach($bits in '0','1'){
 $env:LARP_S01_SLOT_BITS=$bits
 foreach($mode in '0','1','fold64'){
  foreach($feed in '0','1'){
   $env:LARP_VIEW_STRIPES=$mode
   $env:LARP_S01_FEED=$feed
   Invoke-CpuChecks "r2-$mode-$feed-bits$bits" $r2Cases
  }
 }
}
$env:LARP_S01_SLOT_BITS=$env:LARP_S01_FEED=$env:LARP_VIEW_STRIPES='0'

# Ignored deterministic replays & catalog hash equality checks
Invoke-CpuChecks 'pins' @('--ignored','s32_pin_replay')
Invoke-CpuChecks 'catalog-default' @('--ignored','s32_catalog')
$selFiles = Get-ChildItem "$env:S32_FIXTURE/selected-*.txt"
if($selFiles.Count -ne 21){throw "expected 21 selected files, got $($selFiles.Count)"}
foreach($file in $selFiles){
 if((Get-FileHash $file.FullName).Hash -ne (Get-FileHash "$lab/offline-plan/$($file.Name)").Hash){throw "hash mismatch: $($file.Name)"}
}
Write-Host "[catalog-default] 21/21 selected-*.txt SHA-256 exact match"

# Verify catalog hash invariance with Frente 02 flags active
$env:LARP_S02_BOOST_MAKER='0'
$env:LARP_S02_PREWARM='preworld'
$env:LARP_PSO_BIND_TRACE_US='20000'
Invoke-CpuChecks 'catalog-f02flags' @('--ignored','s32_catalog')
foreach($file in Get-ChildItem "$env:S32_FIXTURE/selected-*.txt"){
 if((Get-FileHash $file.FullName).Hash -ne (Get-FileHash "$lab/offline-plan/$($file.Name)").Hash){throw "hash mismatch f02flags: $($file.Name)"}
}
Write-Host "[catalog-f02flags] 21/21 selected-*.txt SHA-256 exact match"
Remove-Item Env:LARP_S02_BOOST_MAKER,Env:LARP_S02_PREWARM,Env:LARP_PSO_BIND_TRACE_US -ErrorAction SilentlyContinue

foreach($u in '0','1'){
 foreach($i in '0','1'){
  $env:LARP_S32_UMAD=$u
  $env:LARP_S32_ISSUE=$i
  Invoke-CpuChecks "mesh-$u-$i" @('--ignored','s32_mesh_host_path')
 }
}
