 . "$PSScriptRoot/check.ps1"
Set-Location $work
$dst='C:/Sant-VI-dev/reflex-32'
python -B -X utf8 install.py
if($LASTEXITCODE){throw 'install'}
Confirm-ReflexFile "$dst/Jogar/bin/latewarp/nvngx_latewarp.dll"
& "$work/test-local.ps1"
foreach($cmd in Get-ChildItem "$dst/*.cmd"|Sort-Object Name){
 $id=$cmd.Name.Substring(0,2)
 $output=& $cmd.FullName --dry-run
 if($LASTEXITCODE){throw "dry $id"}
 $d=$output|ConvertFrom-Json
 if($d.profile -ne $id -or $d.probe.partial){throw 'sensor'}
 $output|Set-Content "$work/evidence/dry-$id.json" -Encoding utf8NoBOM
 "OK $id NVML $($d.probe.samples) FW $($d.env.LARP_FRAME_WARP)"
}
python -B -X utf8 seal.py
if($LASTEXITCODE){throw 'seal'}
if((Get-DrsHashes) -ne $before){throw 'DRS changed'}

