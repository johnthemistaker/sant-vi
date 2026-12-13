$ErrorActionPreference='Stop'
if(Get-Process -Name vodka,larp,leonida,cargo,rustc -ea 0){throw 'Runtime ou build em uso'}
$env:CARGO_HOME='S:/Sant-VI-dev/vodka-20261210/cargo-home'
$env:TEMP='S:/Sant-VI-dev/vodka-20261210/temp';$env:TMP=$env:TEMP
& 'C:/Users/joaop/.cargo/bin/cargo.exe' build --locked --offline --release -p larp --bin vodka
if($LASTEXITCODE){exit $LASTEXITCODE}
& 'C:/Users/joaop/.cargo/bin/cargo.exe' test --locked --offline --release -p larp-gpu --lib trim_pressure_requires_sustained_pressure
exit $LASTEXITCODE
