$ErrorActionPreference='Stop'
$dxc='C:/Program Files (x86)/Windows Kits/10/bin/10.0.26100.0/x64/dxc.exe'
$out="$PSScriptRoot/reader-dxil"
New-Item -Force -ItemType Directory $out |Out-Null
foreach($src in Get-ChildItem shaders/replace/*.compute.hlsl |Where-Object {Select-String -LiteralPath $_.FullName -Quiet 'rt_positions.hlsli'}){
 $bin="$out/$($src.BaseName).dxil"
 & $dxc -nologo -T cs_6_6 -E main -HV 2021 -O3 -Qstrip_reflect $src.FullName -Fo $bin
 if($LASTEXITCODE){throw $src.Name}
 $hash=[Convert]::ToHexString([IO.File]::ReadAllBytes($bin)[4..19]).ToLowerInvariant()
 Write-Output "$($src.BaseName) $hash"
}
