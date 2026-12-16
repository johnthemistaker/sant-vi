$ErrorActionPreference='Stop'
Set-Location (Join-Path $PSScriptRoot '..\..')
$env:RUSTFLAGS='-C target-cpu=native'
$env:CARGO_PROFILE_RELEASE_CODEGEN_UNITS='1'
$env:CARGO_PROFILE_RELEASE_LTO='fat'
$env:CARGO_PROFILE_RELEASE_OPT_LEVEL='3'
$env:VODKA_BUILD_ID="sant-next-$(git rev-parse HEAD)"
if ($LASTEXITCODE) { throw 'Git HEAD' }
cargo build --locked --offline --release -p larp --bin vodka
exit $LASTEXITCODE
