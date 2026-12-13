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
$env:TEMP=$env:TMP="$work/temp"
& $test --test-threads=1 --exact pipeline::blobs::tests::scan_uses_metadata_and_load_validates_payload *> "$work/logs/retry-$rev.log"
$failed=$LASTEXITCODE
Get-Content "$work/logs/retry-$rev.log" -Tail 9
cargo build --locked --offline -j1 --release -p larp --bin vodka *> "$work/logs/build-$rev.log"
if($LASTEXITCODE){Get-Content "$work/logs/build-$rev.log" -Tail 20;throw 'release'}
if((git status --porcelain) -or (git rev-parse --short HEAD) -ne $rev){throw 'changed source'}
Copy-Item "$root/target/release/vodka.exe","$root/target/release/vodka.d" $dest.FullName
if($before -ne ((Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin').Hash -join ',')){throw 'DRS'}
Get-FileHash "$dest/vodka.exe"|Format-List
Write-Output "DRS $before"


if($failed){throw "retry failed"}
