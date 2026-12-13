Set-Location $src
$env:VODKA_BUILD_ID="sant-f3-$(git rev-parse HEAD)"
$rev=git rev-parse --short HEAD
$env:SANT_READER_DIR="$ssd/builds/$rev/bin/shader-replace"
if(!(Test-Path $env:SANT_READER_DIR)){$env:SANT_READER_DIR="$src/target/shader-replace"}
$env:SANT_STOCK_READERS='C:/Sant-VI-dev/pso-20261211/candidata/bin/shader-replace'
$stamp=(Get-Date -Format HHmmss)
Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin'
cargo test --release --locked --offline -j 6 -p larp-gpu --lib --no-run
if($LASTEXITCODE){throw 'GPU test build'}
$bin=Get-ChildItem "$lab/target/release/deps/larp_gpu-*.exe" |Sort-Object LastWriteTime -Descending|Select-Object -First 1
$exe=$bin.FullName
Get-FileHash $exe
& $exe --test-threads=1
$fail=$LASTEXITCODE
& $exe --ignored indexed_package --nocapture
$fail+=$LASTEXITCODE
& $exe --ignored d3d_positions --nocapture
$fail+=$LASTEXITCODE
foreach($name in 'synthetic_timeline','burst09'){
 $env:LARP_TIMELINE_V2='1'
 $env:LARP_TIMELINE_PATH="$lab/evidence/$name-$stamp.tsv"
 & $exe --ignored $name --nocapture
 $fail+=$LASTEXITCODE
}
Remove-Item Env:/LARP_TIMELINE_PATH
cargo test --release --locked --offline -j 6 -p larp-shader --lib -- --test-threads=1
$fail+=$LASTEXITCODE
Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin'
if($fail){throw "suite ($fail)"}

