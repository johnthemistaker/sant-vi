param([string]$Test)
$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
function Invoke-ProfileTest([string]$Case){
 $lines=& $Test --ignored --exact --test-threads=1 --nocapture $Case 2>&1
 $exit=$LASTEXITCODE
 $lines|ForEach-Object { "$_" }
 if($exit -or !($lines -match 'ok\. 1 passed')){throw "Falha no ensaio $Case"}
}
$env:LARP_RT_INDEXED='1'
$env:LARP_TABLE_PAGES='staged'
$env:LARP_WINDOW_GAP='1'
$env:LARP_RT_GUARDS='1'
$env:LARP_CARD_HEAPS='ends128'
$env:LARP_TILE_HEAPS='off'
$env:LARP_HEAP_SPARE='off'
$env:LARP_GEOMETRY_MIB='4'
$env:LARP_GEOMETRY_MOVE='0'
$env:LARP_SUBMIT_AHEAD='0'
$env:LARP_TEX_BLOCK_MB='32'
$env:LARP_TEX_COMPACT='0'
$env:LARP_SUBMIT_RANGE_INDEX=$env:LARP_SUBMIT_FLIGHT_RANGES='1'
$env:LARP_THIN_DEMAND='0'
$env:LARP_SCRATCH_FIT='0'
$env:SANT_MAP_FENCE='1'
foreach($i in 1..4){
 $order=@('0','1','packed')
 if($i%2 -eq 0){[array]::Reverse($order)}
 foreach($mode in $order){
  $env:LARP_HELD_FIT=$mode
  Write-Output "MAIN_GEOMETRY rep=$i mode=$mode"
  Invoke-ProfileTest 'pieces::placement_test::d3d_packed_working_set'
 }
}
$env:SANT_MAP_FENCE=$null
$env:LARP_HELD_FIT='1'
foreach($case in @('regions::d3d_window_boundaries','resource::d3d_stencil_scratch','rt::gpu_test::composed::d3d_composed','rt::gpu_test::d3d_positions','rt::gpu_test::residency::d3d_residency','draw::every_rebound_stride_table_lives_until_the_list_is_released','copyback::readbacks::tests::readback_write_ranges_on_hardware','rr::convert::tests::conversions_on_one_list_share_the_ring_heap_until_the_list_is_released')){
 Invoke-ProfileTest $case
}
$env:LARP_TEX_COMPACT='adaptive'
Invoke-ProfileTest 'texheap::replay::texture_compaction_d3d12_replay'
$env:LARP_TEX_COMPACT='0'
$env:LARP_PSO_ADAPTIVE='1'
$env:LARP_PSO_BIND_HINT='1'
$env:LARP_DEFER_LISTS='1'
foreach($r in 1..4){
 foreach($m in @((1-$r%2),($r%2))){
  $env:LARP_SUBMIT_RANGE_INDEX=$env:LARP_SUBMIT_FLIGHT_RANGES=$env:LARP_HELD_FIT="$m"
  Write-Output "PROFILE_GUEST $r $m"
  Invoke-ProfileTest 'list::wait_tests::deferred_front_order'
 }
}
$env:LARP_PSO_CATALOG="$lab/adaptive.f2"
$env:SANT_EXPECT_RECIPES='88'
$env:SANT_FIXTURE='C:/Sant-VI-dev/runtime-20261211/partida/cache/pipelines'
Invoke-ProfileTest 'pipeline::make::catalog::tests::validate_index'
$env:LARP_PSO_CATALOG="$lab/evidence/trained-test.f2"
$env:SANT_EXPECT_RECIPES='89'
Invoke-ProfileTest 'pipeline::make::catalog::tests::validate_index'
