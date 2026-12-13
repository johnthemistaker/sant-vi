$ErrorActionPreference='Stop'
if (Get-Process -Name vodka,larp,leonida,cargo,rustc -ErrorAction SilentlyContinue) { throw 'Runtime ou build em uso' }
$env:CARGO_HOME='S:/Sant-VI-dev/vodka-20261210/cargo-home'
$env:TEMP='S:/Sant-VI-dev/vodka-20261210/temp'; $env:TMP=$env:TEMP
$src='S:/Sant-VI-dev/vodka-20261210/src'
Push-Location -LiteralPath $src
try {
  & 'C:/Users/joaop/.cargo/bin/cargo.exe' build --locked --offline --release -p larp --bin vodka
  if($LASTEXITCODE){exit $LASTEXITCODE}
  & 'C:/Users/joaop/.cargo/bin/cargo.exe' test --locked --offline --release -p larp-gpu --lib slow_graphics_round_trip
  if($LASTEXITCODE){exit $LASTEXITCODE}
  & 'C:/Users/joaop/.cargo/bin/cargo.exe' test --locked --offline --release -p larp-gpu --lib residency_preserves_success
  exit $LASTEXITCODE
} finally { Pop-Location }

