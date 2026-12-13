$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
$revision=git rev-parse HEAD
if((git status --porcelain) -or $revision -notmatch '^[a-f0-9]{40}$'){throw 'source not clean'}
$env:VODKA_BUILD_ID="sant-f25-$revision"
$dest="$lab/bin/$($revision.Substring(0,12))"
if(Test-Path $dest){throw 'build exists'}
$before=(Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin').Hash -join ','
Write-Output $env:VODKA_BUILD_ID
rustc -Vv
cargo build --locked --release --offline -p larp --bin vodka
if($LASTEXITCODE){exit $LASTEXITCODE}
if($revision -ne (git rev-parse HEAD) -or (git status --porcelain)){throw 'changed while building'}
if($before -ne ((Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin').Hash -join ',')){throw 'DRS changed'}
$out=New-Item -ItemType Directory -Path $dest
Copy-Item -LiteralPath "$lab/target/release/vodka.exe","$lab/target/release/vodka.d" -Destination $out.FullName
Copy-Item -LiteralPath "$lab/src/target/shader-replace" -Destination $out.FullName -Recurse
Get-FileHash "$dest/vodka.exe"|Format-List
Write-Output "DRS $before"
