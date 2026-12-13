$ErrorActionPreference='Stop'
if(Get-Process vodka,larp,cargo,rustc -ea 0){throw 'Host não está livre'}
$dst=Join-Path $PSScriptRoot 'gpu-original'
[void][IO.Directory]::CreateDirectory($dst)
$exe='C:\Sant-VI-dev\vodka-20261210\instancias\A-original\bin\vodka.exe'
$in='C:\ReC-relatorios\_work\runtime-30fps-20261207\SHADER\cache-offline\input\19acd330dacc8f32.bin'
$sdk='C:\Program Files (x86)\Windows Kits\10\bin\10.0.26100.0\x64'
$env:LARP_DXIL="$sdk\dxil.dll"
$env:LARP_EMIT_DUMP=$dst
$env:LARP_CACHE_DIR=$dst
$env:LARP_HOST_MAX_WAVE='32'
$env:LARP_HOST_NVIDIA='1'
$env:LARP_SHADER_REPLACE=Join-Path $dst 'sem-replacements'
[void][IO.Directory]::CreateDirectory($env:LARP_SHADER_REPLACE)
Get-FileHash -LiteralPath $in,$exe | Export-Csv -LiteralPath "$dst/insumos.csv"
& $exe translate --validate --list --jobs 1 $in *> "$dst/traducao.log"
if($LASTEXITCODE){exit $LASTEXITCODE}
foreach($f in Get-ChildItem -LiteralPath $dst -Filter '*.dxil'){
    & "$sdk/dxc.exe" -dumpbin $f.FullName | Set-Content -LiteralPath "$dst/$($f.BaseName).ll"
    if($LASTEXITCODE){exit $LASTEXITCODE}
}
exit 0
