param([string]$Tag)
$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
$ssd='C:/Sant-VI-dev/fase25-20261212'
if($Tag -notmatch '^[a-z]+[0-9]+$' -or (Test-Path "$ssd/$Tag.exe")){throw 'fresh runner name required'}
$env:LARP_NVPROFILE_READONLY="1"
git rev-parse HEAD
cargo test --locked --offline --release -p larp-gpu --lib --no-run
if($LASTEXITCODE){exit $LASTEXITCODE}
$env:TEMP=$env:TMP="$ssd/test-temp"
$t="$ssd/$Tag.exe"
Copy-Item "$lab/target/release/deps/larp_gpu-88b6559415f011d8.exe" $t
Get-FileHash $t|Format-List
& $t --test-threads=1
if($LASTEXITCODE){exit $LASTEXITCODE}
& $t fase25_ --ignored --nocapture --test-threads=1
if($LASTEXITCODE){exit $LASTEXITCODE}
& "$lab/matrix.ps1" -Test $t
if($LASTEXITCODE){exit $LASTEXITCODE}
& "$lab/profiles.ps1" -Test $t
if($LASTEXITCODE){exit $LASTEXITCODE}
