param([string]$Bin,[int]$Rounds=6)
$ErrorActionPreference='Stop'
$modes=@('mixed128','ends128','mixed64','ends64')
$drs=(Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin').Hash -join ','
Get-FileHash -LiteralPath $Bin
foreach($round in 1..$Rounds){
 Write-Output "ROUND $round"
 $start=2*[math]::Floor(($round-1)/2)
 foreach($k in 0..3){
  $index=if($round%2){($start+$k)%4}else{($start+3-$k)%4}
  $env:LARP_CARD_HEAPS=$modes[$index]
  & $Bin --test-threads=1 --nocapture --ignored --exact heaps::replay::d3d_heaps
  if($LASTEXITCODE){throw $env:LARP_CARD_HEAPS}
 }
}
if($drs -ne ((Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin').Hash -join ',')){throw 'DRS difference'}
Write-Output 'DRS unchanged'
