$ErrorActionPreference='Stop'
$work=$PSScriptRoot
$root='S:/Sant-VI-dev/fase32-20261212'
. "$root/env.ps1"
$rev=git rev-parse --short HEAD
if((git status --porcelain) -or (Get-Process vodka,larp,vereda,game_scarlett_master,rustc,cargo -ErrorAction Ignore)){throw 'busy'}
$env:S32_DXIL="$root/gpu-matrix/095d38c/mesh-corpus"
$env:VODKA_BUILD_ID="sant-32-mesh-$(git rev-parse HEAD)"
$before=(Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin').Hash -join ','
$dest=New-Item -ItemType Directory "$work/bin/$rev" -Force
$test="$dest/runner.exe"
cargo test --locked --offline -j1 --release -p larp-gpu --lib --no-run *> "$work/logs/tests-$rev.log"
if($LASTEXITCODE){Get-Content "$work/logs/tests-$rev.log" -Tail 30;throw 'test build'}
$runner=Get-ChildItem "$root/target/release/deps/larp_gpu-*.exe"|Sort-Object LastWriteTime -Descending|Select-Object -First 1
Copy-Item $runner.FullName $test
foreach($u in '0','1'){foreach($i in '0','1'){
 $env:LARP_S32_UMAD=$u
 $env:LARP_S32_ISSUE=$i
 $out=& $test --test-threads=1 --nocapture --ignored --exact pipeline::mesh_variant::s32_mesh_host_path 2>&1
 $out|Add-Content "$work/logs/host-$rev.log"
 if($LASTEXITCODE -or !($out -match '1 passed') -or ($out -match 'S32HOST ').Count -ne 6){throw 'host path'}
}}
Remove-Item Env:LARP_S32_UMAD,Env:LARP_S32_ISSUE
& $test --test-threads=1 pipeline::manifest:: pipeline::blobs:: pipeline::make::feedback:: pipeline::make::resident:: pipeline::host:: pipeline::tests:: *> "$work/logs/regression-$rev.log"
if($LASTEXITCODE){throw 'regression'}
Get-Content "$work/logs/regression-$rev.log" -Tail 3
cargo build --locked --offline -j1 --release -p larp --bin vodka *> "$work/logs/build-$rev.log"
if($LASTEXITCODE){Get-Content "$work/logs/build-$rev.log" -Tail 20;throw 'release'}
if((git status --porcelain) -or (git rev-parse --short HEAD) -ne $rev){throw 'changed source'}
Copy-Item "$root/target/release/vodka.exe","$root/target/release/vodka.d" $dest.FullName
if($before -ne ((Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin').Hash -join ',')){throw 'DRS'}
Get-FileHash "$dest/vodka.exe"|Format-List
Write-Output "DRS $before"

