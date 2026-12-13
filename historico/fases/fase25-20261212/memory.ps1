param([string]$Test,[int]$Pairs=6,[string]$Suite='all')
$ErrorActionPreference='Stop'
function Invoke-CaseSant([string]$Name){
 Write-Output "CASE $i $Name move=$env:LARP_GEOMETRY_MOVE tile=$env:LARP_TILE_HEAPS card=$env:LARP_CARD_HEAPS chunk=$env:LARP_GEOMETRY_MIB spare=$env:LARP_HEAP_SPARE"
 $out=& $Test --ignored --nocapture --test-threads=1 $Name 2>&1
 $code=$LASTEXITCODE
 $out|ForEach-Object { "$_" }
 if($code -or !($out -match 'ok\. 1 passed')){throw "Failed $Name ($code)"}
}
foreach($i in 1..$Pairs) {
 $env:LARP_GEOMETRY_MOVE='off'
 $env:LARP_CARD_HEAPS='ends128'
 $env:LARP_TILE_HEAPS='split'
 $env:LARP_HEAP_SPARE='off'
 $env:LARP_GEOMETRY_MIB='4'
 if($i%2){$env:SANT_MEM_BA=$null}else{$env:SANT_MEM_BA='1'}
 if($Suite -in 'all','tex'){Invoke-CaseSant 'texture_compaction_pressure_ab'}
 if($Suite -in 'all','pack'){
 # Sparse span placement now runs through matrix.ps1
 $orders=@('off','adaptive')
 if(!($i%2)){[array]::Reverse($orders)}
 foreach($o in $orders){
 $env:LARP_HEAP_SPARE=$o
 Invoke-CaseSant 'd3d_tile_spare_ab'
 }}
 if($Suite -in 'all','mix'){
 $env:SANT_MIX='1'
 $arms=@('off/off/4/ends128/off','off/off/4/ends64/off','rt/off/4/ends128/off','split/off/4/ends128/off','split/1/4/ends128/off','split/adaptive/4/ends128/adaptive','split/adaptive/1/ends128/adaptive','split/adaptive/4/ends64/adaptive')
 if(!($i%2)){[array]::Reverse($arms)}
 foreach($arm in $arms){
 $env:LARP_TILE_HEAPS,$env:LARP_GEOMETRY_MOVE,$env:LARP_GEOMETRY_MIB,$env:LARP_CARD_HEAPS,$env:LARP_HEAP_SPARE=$arm.Split('/')
 Invoke-CaseSant 'd3d_relocate'
 }
 }
}
