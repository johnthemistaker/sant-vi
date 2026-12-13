$ErrorActionPreference='Stop'
if(Get-Process vodka,game_scarlett_master,larp,vereda,clancy -ErrorAction Ignore){throw 'busy'}
$work=$PSScriptRoot
$dst='C:/Sant-VI-dev/experimentos-32'
Set-Location $work
if(!(Test-Path "$work/evidence/host-proof.json")){
 python -B -X utf8 proof.py
 if($LASTEXITCODE){throw 'proof'}
}
python -B -X utf8 install.py
if($LASTEXITCODE){throw 'install'}
foreach($cmd in Get-ChildItem "$dst/*.cmd"|Sort-Object Name){
 $id=$cmd.Name.Substring(0,2)
 $dry="$work/evidence/dry-$id.json"
 if(!(Test-Path $dry)){
  $raw=& $cmd.FullName --dry-run
  if($LASTEXITCODE){throw "dry $id"}
  $data=$raw|ConvertFrom-Json
  if($data.profile -ne $id -or $data.probe.partial -ne 0){throw 'probe'}
  $raw|Set-Content $dry -Encoding utf8NoBOM
  Write-Output "dry $id ok NVML/GPM $($data.probe.samples)"
 }
}
python -B -X utf8 seal.py
if($LASTEXITCODE){throw 'seal'}

