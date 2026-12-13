. "$PSScriptRoot/env.ps1"
New-Item -ItemType Directory -Force "$w/logs","$w/temp","$w/evidence" | Out-Null
$runner="$w/target/production-tests.exe"
if(!$runner){throw 'build test first'}
$lab="S:/Sant-VI-dev/fase32-20261212"
$env:S32_FIXTURE="$w/temp/offline-plan"
$env:S32_CHUNKS="$env:S32_FIXTURE/chunks.txt"
$env:S32_DXIL="$lab/gpu-matrix/095d38c/mesh-corpus"
New-Item -ItemType Directory -Force $env:S32_FIXTURE | Out-Null
Get-ChildItem "$env:S32_FIXTURE" -Filter '*selected-*.txt' -ErrorAction SilentlyContinue | Remove-Item -Force
Get-ChildItem "$lab/offline-plan" -File | Where-Object Name -NotLike 'selected-*' | Copy-Item -Destination $env:S32_FIXTURE -Force

# Stage read-only seed32 catalog fixture on S: for Rust-vs-replay equivalence check
$seedDir="$w/temp/seed32-catalog"
New-Item -ItemType Directory -Force $seedDir | Out-Null
Copy-Item "$w/../02-pso-r2/temp/seed32-catalog/created-pipelines.bin" "$seedDir/created-pipelines.bin" -Force
Copy-Item "$w/../02-pso-r2/temp/seed32-catalog/created-shaders.bin" "$seedDir/created-shaders.bin" -Force
Copy-Item "$w/../auditoria-32-20261212/resident.s3" "$seedDir/resident.s3" -Force
Copy-Item "$w/../02-pso-r2/data/seed32-drawn-pipelines.txt" "$seedDir/drawn-pipelines.txt" -Force
Copy-Item "$w/../02-pso-r2/data/seed32-quad-pipelines.txt" "$seedDir/quad-pipelines.txt" -Force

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

# 1. Frente 02 R2 toggle/opt-in matrix
foreach($boost in '0','1'){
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

# 2. Untouched pipeline::blobs unit tests (single pass)
Invoke-CpuChecks 'blobs' @('pipeline::blobs::')
Invoke-CpuChecks 'sync' @('fence::tests::','submitahead::tests::','timeline::integer_encoder_matches_tsv','s03a_late')

# 3. Inherited R2 CPU regression matrix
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

# 4. Deterministic ignored replays (renaming first 21 selected-*.txt before second run to prevent false-positive reuse)
Invoke-CpuChecks 'pins' @('--ignored','s32_pin_replay')
Invoke-CpuChecks 'catalog-default' @('--ignored','s32_catalog')
$selFiles = Get-ChildItem "$env:S32_FIXTURE/selected-*.txt"
if($selFiles.Count -ne 21){throw "expected 21 selected files (default), got $($selFiles.Count)"}
foreach($file in $selFiles){
 if((Get-FileHash $file.FullName).Hash -ne (Get-FileHash "$lab/offline-plan/$($file.Name)").Hash){throw "hash mismatch default: $($file.Name)"}
}
Write-Host "[catalog-default] 21/21 selected-*.txt SHA-256 exact match"

# Rename first 21 files before second catalog execution
$selFiles | Rename-Item -NewName { "first-" + $_.Name }
$env:LARP_S02_BOOST_MAKER='1'
$env:LARP_S02_PREWARM='preworld'
$env:LARP_PSO_BIND_TRACE_US='20000'
Invoke-CpuChecks 'catalog-f02flags' @('--ignored','s32_catalog')
$selFiles2 = Get-ChildItem "$env:S32_FIXTURE/selected-*.txt"
if($selFiles2.Count -ne 21){throw "expected 21 fresh selected files (f02flags), got $($selFiles2.Count)"}
foreach($file in $selFiles2){
 if((Get-FileHash $file.FullName).Hash -ne (Get-FileHash "$lab/offline-plan/$($file.Name)").Hash){throw "hash mismatch f02flags: $($file.Name)"}
}
Write-Host "[catalog-f02flags] 21/21 fresh selected-*.txt SHA-256 exact match"
Remove-Item Env:LARP_S02_BOOST_MAKER,Env:LARP_S02_PREWARM,Env:LARP_PSO_BIND_TRACE_US -ErrorAction SilentlyContinue

# 5. Standalone single-startup & Rust prewarm::select key export on BOTH real catalogs
$env:S02_CATALOG_DIR=$env:S32_FIXTURE
$env:S02_PREWARM_OUT="$w/evidence/rust-prewarm-offline-plan.tsv"
Invoke-CpuChecks 'startup-offline-plan' @('--ignored','s02_catalog_startup_and_prewarm_equiv')

$env:S02_CATALOG_DIR=$seedDir
$env:S02_PREWARM_OUT="$w/evidence/rust-prewarm-seed32.tsv"
Invoke-CpuChecks 'startup-seed32' @('--ignored','s02_catalog_startup_and_prewarm_equiv')
Remove-Item Env:S02_CATALOG_DIR,Env:S02_PREWARM_OUT -ErrorAction SilentlyContinue

# 6. Mesh host path 4x matrix
foreach($u in '0','1'){
 foreach($i in '0','1'){
  $env:LARP_S32_UMAD=$u
  $env:LARP_S32_ISSUE=$i
  Invoke-CpuChecks "mesh-$u-$i" @('--ignored','s32_mesh_host_path')
 }
}
