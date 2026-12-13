# CPU translation and Windows SDK DXIL validator only. No host or cache lookup.
. "$PSScriptRoot/env.ps1"
Set-Location "$w/gpu"
if((git status --porcelain) -or (Get-Process cargo,rustc -ErrorAction Ignore)){throw 'busy'}
$rev=git rev-parse --short HEAD
$out="$w/logs/shader-$rev.log"
$env:S32_DXIL="$w/gpu-matrix/$rev/mesh-corpus"
$dst=New-Item -ItemType Directory -Path $env:S32_DXIL -Force
foreach($src in (Get-ChildItem -LiteralPath "$w/mesh-corpus" -File -Filter '*.container')){
 $t=Join-Path $dst.FullName $src.Name
 if(!(Test-Path -LiteralPath $t)){Copy-Item -LiteralPath $src.FullName -Destination $t}
 if((Get-FileHash $t).Hash -ne (Get-FileHash $src.FullName).Hash){throw $t}
}
cargo test --locked --offline -j1 --release -p larp-shader --lib --no-run *> $out
if($LASTEXITCODE){Get-Content $out -Tail 20;throw 'shader compile'}
$runner="$w/gpu-matrix/$rev/runner.exe"
Copy-Item "$w/target/release/deps/larp_shader-805cdd65883e7eb8.exe" -Destination $runner
foreach($u in 0,1){foreach($i in 0,1){
 $env:LARP_S32_UMAD="$u";$env:LARP_S32_ISSUE="$i"
 "UMAD=$u ISSUE=$i"|Add-Content $out
 & $runner --test-threads=1 *>> $out
 if($LASTEXITCODE){Get-Content $out -Tail 20;throw 'shader suite'}
 & $runner --test-threads=1 --exact emit::s32_mesh_corpus --nocapture --ignored *>> $out
 if($LASTEXITCODE){Get-Content $out -Tail 20;throw 'DXIL corpus'}
}}
Get-Content $out|Select-String '^test result:|UMAD='|ForEach-Object Line
Set-Location $w
python -X utf8 -B gpu32.py
if($LASTEXITCODE){throw 'DXIL proof'}
