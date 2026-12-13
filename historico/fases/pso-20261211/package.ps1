# Local binary and existing redistributables only. Does not run a program from the package.
$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
$source='C:/Sant-VI-dev/comparativo-20261210/vodka-0.5.2/bin'
$stage='C:/Sant-VI-dev/pso-20261211/candidata'
$intel='C:/Users/joaop/Projetos/Lancador/sdk/intel/xefg-3.0.2'
$rev=git -C "$lab/src" rev-parse HEAD
if($rev -ne '8edf6cd3ff1791dbccec1f91b7935e17ca3a5d57' -or (git -C "$lab/src" status --porcelain)){throw 'wrong source'}
$exe="$lab/bin/8edf6cd/vodka.exe"
if(!(Test-Path -LiteralPath $exe) -or (Get-PSDrive C).Free -lt 3GB){throw 'binary missing or insufficient room'}
if(Test-Path -LiteralPath $stage){throw "already exists"}
foreach($d in @('C:/Sant-VI-dev','C:/Sant-VI-dev/pso-20261211','C:/Sant-VI-dev/comparativo-20261210','C:/Sant-VI-dev/comparativo-20261210/vodka-0.5.2',$source,$intel)){
 if ((Get-Item -LiteralPath $d).Attributes -band [IO.FileAttributes]::ReparsePoint){throw $d}
}
if(Get-ChildItem -LiteralPath $source -Recurse -Force -Attributes ReparsePoint){throw 'no junctions'}
New-Item -ItemType Directory "$stage/bin" |Out-Null
$items=[Collections.Generic.List[object]]::new()
function Copy-PsoChecked([string]$From,[string]$Name) {
    $dest=Join-Path $stage $Name
    $parent=Split-Path -Parent $dest
    [IO.Directory]::CreateDirectory($parent)|Out-Null
    if(Test-Path -LiteralPath $dest){throw $Name}
    Copy-Item -LiteralPath $From -Destination $dest
    $sum=(Get-FileHash -LiteralPath $From).Hash
    if ((Get-FileHash -LiteralPath $dest).Hash -ne $sum){throw $Name}
    $items.Add([ordered]@{name=$Name;sha256=$sum})
}
foreach($file in Get-ChildItem $source -File -Recurse){
    $rel=[IO.Path]::GetRelativePath($source,$file.FullName)
    if ($rel -eq 'vodka.exe'){continue}
    if($rel -notmatch '^(D3D12|shader-replace|dlss|streamline)[\\/]|^bindings.ini$'){throw $rel}
    Copy-PsoChecked $file.FullName "bin/$rel"
}
Copy-PsoChecked $exe 'bin/vodka.exe'
Copy-PsoChecked "$lab/metadata/priority-seed.txt" 'first-use-seed.txt'
$envCommon=[ordered]@{
 LARP_LAZY_PIPELINES='1'
 LARP_WAIT_PIPELINES='1'
 LARP_QUAD_VARIANT_WAIT='1'
 LARP_TITLE_PRESENT_RAW='1'
 LARP_MEM_LOG='1'
 LARP_CARD_TIMES='1'
 LARP_RESOLUTION='1920x1080'
 LARP_LOG='info'
 LARP_SHADER_REPLACE="$stage/bin/shader-replace"
 LARP_DLSS_PATH="$stage/bin/dlss"
 LARP_STREAMLINE_DIR="$stage/bin/streamline"
 LARP_XESS_PATH=$intel
}
$manifest=[ordered]@{
 revision=$rev
 upstream='9ce1d887eb00ee79cb7f100540f69634b7e74a04'
 referenceWithMeter='f4c40ca5d014bdbc7ee6045b78c571f339e52db0'
 console='series-x'
 streamBudget=2800
 texture='Full'
 common=$envCommon
 candidateOnly=[ordered]@{LARP_PSO_AHEAD='1';LARP_PSO_SEED="$stage/first-use-seed.txt";LARP_PSO_READ_AHEAD='1'}
 off=[ordered]@{LARP_PSO_AHEAD='0'}
 xess2=[ordered]@{LARP_UPSCALER='xess';LARP_XESS_FG='2';LARP_FRAME_GENERATION='off'}
 files=$items
}
$manifest|ConvertTo-Json -Depth 5| Set-Content -Encoding utf8NoBOM "$stage/manifest.json"
Copy-Item -LiteralPath "$stage/manifest.json" -Destination "$lab/evidence/final-package.json"
Get-FileHash "$stage/bin/vodka.exe"|Format-List

