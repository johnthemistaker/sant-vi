param([Parameter(Mandatory=$true)][string]$Bin,[Parameter(Mandatory=$true)][string]$Name)
. "$PSScriptRoot\env.ps1"
$dir=Join-Path 'C:\Sant-VI-dev\Next-build' $Name
if(!(Test-Path $dir)){New-Item -ItemType Directory -Path $dir | Out-Null}
Set-Location $dir
$env:LARP_HOST_MAX_WAVE='32'
$env:LARP_HOST_NVIDIA='1'
$env:LARP_VIEW_LIMIT='999999'
$env:LARP_SHADER_REPLACE="$Bin\shader-replace"
$env:LARP_DATA_DIR="$dir\data"
$env:LARP_CACHE_DIR="$dir\cache"
$env:LARP_NVPROFILE_READONLY='1'
$env:LARP_DXIL='C:\Program Files (x86)\Windows Kits\10\bin\10.0.26100.0\x64\dxil.dll'
$env:LARP_EMIT_DUMP=(New-Item -ItemType Directory -Path "$dir\dxil").FullName
$inputFile='C:\Users\joaop\Projetos\Sant-VI\gta-6\GTA6.Xbox.v1.0.2.1\shaders.rpf'
& "$Bin\vodka.exe" translate --validate --list --jobs 6 $inputFile 1> "$PSScriptRoot\logs\$Name.txt" 2> "$PSScriptRoot\logs\$Name.err"
$rc=$LASTEXITCODE
Get-Content "$PSScriptRoot\logs\$Name.txt" -Head 16
exit $rc

