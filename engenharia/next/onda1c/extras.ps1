. "$PSScriptRoot\env.ps1"
$env:SANT_READER_DIR='C:\Sant-VI-dev\Sant-VI-Next\bin\shader-replace'
$env:SANT_STOCK_READERS='C:\Sant-VI-dev\Next-build\sem-leitores'
$env:S32_CHUNKS='S:\Sant-VI-dev\fase32-20261212\offline-plan\chunks.txt'
$env:S32_DXIL='S:\Sant-VI-dev\fase32-20261212\gpu-matrix\095d38c\mesh-corpus'
$exe=(Get-Content -Raw "$v\gpu-exe.txt").Trim()
foreach($i in 0..3){
 $env:LARP_S32_UMAD=[string]($i -band 1)
 $env:LARP_S32_ISSUE=[string]($i -shr 1)
 $cases=@("s32_mesh_host_path")
 if(!$i){$cases+=@('indexed_package','s32_pin_replay')}
 & $exe --ignored --test-threads=1 @cases *> "$v\mesh-$i.log"
 if($LASTEXITCODE){Get-Content "$v\mesh-$i.log" -Tail 15;throw 'extras'}
 Get-Content "$v\mesh-$i.log" -Tail 3
}
