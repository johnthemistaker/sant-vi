$ErrorActionPreference='Stop'
if(Get-Process vodka,larp,leonida,cargo,rustc -ea 0){throw 'Runtime ou build em uso'}
$env:CARGO_HOME='S:/Sant-VI-dev/vodka-20261210/cargo-home';$env:TEMP='S:/Sant-VI-dev/vodka-20261210/temp';$env:TMP=$env:TEMP
& 'C:/Users/joaop/.cargo/bin/cargo.exe' test --locked --offline --release -p larp-gpu --lib -- --test-threads=1
exit $LASTEXITCODE
