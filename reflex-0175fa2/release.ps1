 . "$PSScriptRoot/check.ps1"
cargo build --release -j1 --locked --offline -p larp --bin vodka *> "$work/logs/build-$rev.log"
if($LASTEXITCODE){Get-Content "$work/logs/build-$rev.log" -Tail 35;throw 'build'}
if((git rev-parse --short HEAD) -ne $rev -or (git status --porcelain)){throw 'changed'}
Copy-Item "$root/target/release/vodka.exe","$root/target/release/vodka.d" $bin.FullName
Get-FileHash "$bin/vodka.exe"|Format-List
if((Get-DrsHashes) -ne $before){throw 'DRS changed'}
