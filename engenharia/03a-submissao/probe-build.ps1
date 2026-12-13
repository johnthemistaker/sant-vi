# Optional diagnostic binary only. Never starts the runtime. Separate target and build id.
. "$PSScriptRoot/env.ps1"
if(git status --porcelain){throw 'dirty'}
$sha=git rev-parse HEAD
$env:VODKA_BUILD_ID="sant-03a-probe-$sha"
$env:CARGO_TARGET_DIR="$w/diagnostic-target"
Assert-FreeQueue
$ErrorActionPreference='Continue'
cargo build --release -j1 --offline --locked -p larp --bin vodka --features s03a *> "$w/temp/probe-build.log"
$rc=$LASTEXITCODE
$ErrorActionPreference='Stop'
if($rc -or (git rev-parse HEAD) -ne $sha -or (git status --porcelain)){throw 'probe build'}
Get-FileHash "$env:CARGO_TARGET_DIR/release/vodka.exe"
