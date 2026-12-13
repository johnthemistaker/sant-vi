Set-Location $src
$env:VODKA_BUILD_ID="sant-f3-$(git rev-parse HEAD)"
if(git status --porcelain){throw 'dirty'}
cargo build --release --locked --offline -j 6 -p larp --bin vodka
if($LASTEXITCODE){throw 'build failed'}
$rev=git rev-parse --short HEAD
$dest=New-Item -ItemType Directory "$lab/bin/$rev"
Copy-Item "$lab/target/release/vodka.exe","$lab/target/release/vodka.d" $dest.FullName
Copy-Item "$src/target/shader-replace" $dest.FullName -Recurse
Get-FileHash "$($dest.FullName)/vodka.exe"
Set-Location $lab
python -X utf8 -B -c "from seed import pack;pack('$rev')"
if($LASTEXITCODE){throw 'pack failed'}
