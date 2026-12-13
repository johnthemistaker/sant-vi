. "$PSScriptRoot/env.ps1"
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
 & $runner --test-threads=1 --nocapture @filters *> $out
 if($LASTEXITCODE -or !(Select-String -Path $out -Pattern 'test result: ok. [1-9]')){Get-Content $out -Tail 25;throw $label}
 Get-Content $out -Tail 2
}
$cases=@('s01_','placed_view_tests::','fenced_repeated_and_individually_timed_lists','s31_','s32_','list::thin::','heapfeed::','host::sendprep::','host::copy_span_tests','host::copy_stream','pipeline::make::feedback','pipeline::make::resident','pipeline::make::tests','watch::sweep::','heaps::tests::','overlay::','descriptor::stage::tests::range_filter','descriptor::host::tests::recycling','descriptor::host::tests::dynamic_slots','a_pooled_block_goes_back','blocks_given_back','views_start_at_the_first_level','slots_showing_batch_tests','tablefill::layout_tests')
foreach($bits in '0','1'){
$env:LARP_S01_SLOT_BITS=$bits
foreach($mode in '0','1','fold64'){
 foreach($feed in '0','1'){
  $env:LARP_VIEW_STRIPES=$mode
  $env:LARP_S01_FEED=$feed
  Invoke-CpuChecks "$mode-$feed-bits$bits" $cases
 }
}
}
$env:LARP_S01_SLOT_BITS=$env:LARP_S01_FEED=$env:LARP_VIEW_STRIPES='0'
Invoke-CpuChecks 'pins' @('--ignored','s32_pin_replay')
Invoke-CpuChecks 'catalog' @('--ignored','s32_catalog')
foreach($file in Get-ChildItem "$env:S32_FIXTURE/selected-*.txt"){
 if((Get-FileHash $file.FullName).Hash -ne (Get-FileHash "$lab/offline-plan/$($file.Name)").Hash){throw $file.Name}
}
foreach($u in '0','1'){
 foreach($i in '0','1'){
  $env:LARP_S32_UMAD=$u
  $env:LARP_S32_ISSUE=$i
  Invoke-CpuChecks "mesh-$u-$i" @('--ignored','s32_mesh_host_path')
 }
}
