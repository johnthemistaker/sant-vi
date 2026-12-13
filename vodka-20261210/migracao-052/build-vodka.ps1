$ErrorActionPreference = 'Stop'
if (Get-Process vodka,larp,clancy,cargo,rustc -ErrorAction SilentlyContinue) { throw 'Host em uso' }
$base = 'S:/Sant-VI-dev/vodka-20261210'
$env:CARGO_HOME = "$base/cargo-home"
$env:TEMP = "$base/temp"
$env:TMP = $env:TEMP
$cargo = 'C:/Users/joaop/.cargo/bin/cargo.exe'
& $cargo test --locked --offline --release -p larp-gpu --lib -- --test-threads=1
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $cargo build --locked --offline --release -p larp --bin vodka
exit $LASTEXITCODE
