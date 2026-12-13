param([string]$Test,[int]$Reps=4)
$ErrorActionPreference='Stop'
$env:TEMP=$env:TMP='C:/Sant-VI-dev/fase25-20261212/test-temp'
$env:LARP_NVPROFILE_READONLY='1'
function Invoke-GpuFixture([string]$Case) {
 $lines=& $Test --ignored --exact --test-threads=1 --nocapture $Case 2>&1
 $exit=$LASTEXITCODE
 $lines|ForEach-Object { "$_" }
 if($exit -or !($lines -match 'ok\. 1 passed')){throw "Falha no ensaio $Case"}
}
$env:LARP_DEFER_LISTS='0'
Invoke-GpuFixture 'list::wait_tests::wait32_mask_on_guest_queues'
$env:LARP_DEFER_LISTS=$null
foreach($r in 30,40,60){
 $env:LARP_FRAME_RATE="$r"
 $env:LARP_EVENT_CAP='1'
 Invoke-GpuFixture 'frame::profile_clock_events'
}
$env:LARP_EVENT_CAP=$env:LARP_FRAME_RATE=$null
$env:LARP_CARD_HEAPS='ends128'
$env:LARP_TILE_HEAPS='split'
$env:LARP_HEAP_SPARE='off'
$env:SANT_MAP_FENCE='1'
foreach($i in 1..$Reps) {
 $order=@('0','1','packed')
 if($i%2 -eq 0){[array]::Reverse($order)}
 foreach($mode in $order){
  $env:LARP_HELD_FIT=$mode
  $env:LARP_GEOMETRY_MIB='4'
  Write-Output "FENCE_CASE rep=$i mode=$mode"
  Invoke-GpuFixture 'pieces::placement_test::d3d_packed_working_set'
 }
}
$env:SANT_MAP_FENCE=$null
$env:LARP_HELD_FIT='0'
$env:LARP_TILE_HEAPS='off'
foreach($i in 1..$Reps){
 if($i%2){$env:SANT_MEM_BA=$null}else{$env:SANT_MEM_BA='1'}
 Invoke-GpuFixture 'texheap::replay::texture_compaction_pressure_ab'
}
$env:SANT_MEM_BA=$null
foreach($on in '0','1'){
 $env:LARP_SUBMIT_AHEAD=$on
 Invoke-GpuFixture 'submitahead::ordered_gpu_queue'
}
$env:LARP_SUBMIT_AHEAD='0'
