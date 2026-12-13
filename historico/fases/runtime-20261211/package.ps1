# Private staging only. No program from a runtime package is launched.
$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
$tag='run-Build-20261211-185026-005'
$built="$lab/bin/$tag"
$control='C:/Sant-VI-dev/pso-20261211/candidata'
$stage='C:/Sant-VI-dev/runtime-20261211/candidata'
if(Test-Path -LiteralPath $stage){throw 'private package already exists'}
$head=git -C "$lab/src" rev-parse HEAD
if($head -ne '3ebf188afbcecbce7f0cce92e796d2a3874000ef' -or (git -C "$lab/src" status --porcelain)){throw 'source not final'}
foreach($d in @('C:/Sant-VI-dev','C:/Sant-VI-dev/pso-20261211','C:/Sant-VI-dev/runtime-20261211',$control,$built)){
 if((Get-Item -LiteralPath $d).Attributes -band [IO.FileAttributes]::ReparsePoint){throw $d}
}
foreach($d in $control,$built){
 if(Get-ChildItem -LiteralPath $d -Recurse -Force -Attributes ReparsePoint){throw 'junction'}
}
$src=Get-Content "$control/manifest.json" -Raw |ConvertFrom-Json -AsHashtable
if($src.revision -ne '8edf6cd3ff1791dbccec1f91b7935e17ca3a5d57'){throw 'PSO mismatch'}
$readers=@(Get-ChildItem "$lab/reader-dxil/*.dxil"|Select-Object -ExpandProperty Name)
if($readers.Count -ne 6){throw 'readers'}
foreach($name in $readers){
 if((Get-FileHash "$built/shader-replace/$name").Hash -ne (Get-FileHash "$lab/reader-dxil/$name").Hash){throw $name}
}
if(!(Test-Path "$built/vodka.exe") -or (Get-PSDrive C).Free -lt 3GB){throw 'no binary or space'}
$files=[Collections.Generic.List[object]]::new()
$changes=[Collections.Generic.List[string]]::new()
foreach($item in $src.files){
 $name=$item.name.Replace('\','/')
 $from="$control/$name"
 if((Get-FileHash -LiteralPath $from).Hash -ne $item.sha256){throw $name}
 if($name -eq 'bin/vodka.exe'){$from="$built/vodka.exe";$changes.Add($name)}
 if($name -like 'bin/shader-replace/*' -and $readers -contains (Split-Path -Leaf $name)){
   $from="$built/shader-replace/$(Split-Path -Leaf $name)"
   $changes.Add($name)
 }
 $dest=[IO.Path]::GetFullPath("$stage/$name")
 if(!$dest.StartsWith([IO.Path]::GetFullPath($stage)+'\',[StringComparison]::OrdinalIgnoreCase)){throw $dest}
 if(Test-Path -LiteralPath $dest){throw $name}
 [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dest)) | Out-Null
 Copy-Item -LiteralPath $from -Destination $dest
 $hash=(Get-FileHash $dest).Hash
 if($hash -ne (Get-FileHash -LiteralPath $from).Hash){throw $name}
 $files.Add([ordered]@{name=$name;sha256=$hash})
}
if($changes.Count -ne 7 -or $files.Count -ne 190){throw 'unexpected package'}
$src.revision=$head
$src['psoRevision']='8edf6cd3ff1791dbccec1f91b7935e17ca3a5d57'
$src['build']=$built
$src['changes']=$changes
$src['privateOnly']=$true
$src.common.LARP_SHADER_REPLACE="$stage/bin/shader-replace"
$src.common.LARP_DLSS_PATH="$stage/bin/dlss"
$src.common.LARP_STREAMLINE_DIR="$stage/bin/streamline"
$src.candidateOnly.LARP_PSO_SEED="$stage/first-use-seed.txt"
$src.candidateOnly['LARP_RT_INDEXED']='1'
$src.candidateOnly['LARP_TABLE_PAGES']='staged'
$src.candidateOnly['LARP_CARD_HEAPS']='ends128'
$src.off=[ordered]@{LARP_PSO_AHEAD='0';LARP_PSO_READ_AHEAD='0';LARP_RT_INDEXED='0';LARP_TABLE_PAGES='0';LARP_CARD_HEAPS='mixed128';LARP_SHADER_REPLACE="$control/bin/shader-replace"}
$src['xessSR']=[ordered]@{LARP_UPSCALER='xess';LARP_XESS_FG='0';LARP_FRAME_GENERATION='off'}
$src.files=$files
$src|ConvertTo-Json -Depth 6|Set-Content -Encoding utf8NoBOM "$stage/manifest.json"
Copy-Item "$stage/manifest.json" "$lab/evidence/manifest.json"
Get-FileHash "$stage/bin/vodka.exe" |Format-List
$env:SANT_STOCK_READERS="$control/bin/shader-replace"
$env:SANT_READER_DIR="$stage/bin/shader-replace"
& 'C:/Sant-VI-dev/runtime-20261211/runtime-qa1.exe' --test-threads=1 --ignored --exact shader_replace::indexed_package
if($LASTEXITCODE){throw 'invalid reader ABI'}
