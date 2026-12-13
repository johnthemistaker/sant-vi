$ErrorActionPreference='Stop'
$labdir=$PSScriptRoot
$root='S:/Sant-VI-dev/fase32-20261212'
. "$root/env.ps1"
$work=$labdir
$cur='C:/Sant-VI-dev/manual-5c6e86d'
$dep='S:/Sant-VI-dev/reflex2-download-20261212'
$ref=Get-Content "$dep/verificacao.json" -Raw|ConvertFrom-Json
function Confirm-ReflexFile([string]$File){
 $f=Get-Item -LiteralPath $File
 $sign=Get-AuthenticodeSignature -LiteralPath $f.FullName
 $hash=(Get-FileHash -LiteralPath $f.FullName).Hash
 if($f.Length -ne 931952 -or $hash -ne '4CD075C1602458F731480DB39C8C84965FB15C36E77C5ECC3304A6C199A893D2' -or $ref.sha256 -ne $hash -or $sign.Status -ne 'Valid' -or $sign.SignerCertificate.Subject -ne $ref.signer -or $sign.SignerCertificate.Thumbprint -ne '7B7B0B6697AFB438CF6F65A155F00E86676FB186' -or $f.VersionInfo.FileVersion -ne '310,7,0,0'){throw 'DLL mismatch'}
 Write-Output "Valid NVIDIA $hash $($f.VersionInfo.FileVersion) $($f.FullName)"
}
Confirm-ReflexFile $ref.file
if(Get-Process vodka,larp,game_scarlett_master,clancy,vereda,rustc,cargo -EA Ignore){throw 'busy'}
if(git status --porcelain){throw 'dirty'}
$rev=git rev-parse --short HEAD
$env:VODKA_BUILD_ID="sant-reflex-$(git rev-parse HEAD)"
$env:LARP_FRAME_WARP_DLL_BLAKE3='983e318e47b769edb7c51d572ff8b24f6215d02933857f259cb2bb6db1a45628'
$env:LARP_DLSS_PATH="$cur/Jogar/bin/dlss"
$bin=New-Item -ItemType Directory "$work/bin/$rev" -Force
$env:TEMP=$env:TMP=(New-Item -ItemType Directory "$work/temp" -Force).FullName
function Get-DrsHashes { (Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin').Hash -join ',' }
$before=Get-DrsHashes
if($before -ne (((Get-Content "$cur/Jogar/suporte/drs.json" -Raw|ConvertFrom-Json).Hash) -join ',')){throw "DRS $before"}
"DRS $before"
