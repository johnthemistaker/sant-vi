param([switch]$LauncherOnly)
. "$PSScriptRoot/env.ps1"
if(!$LauncherOnly){
cargo test --release --locked --offline -j1 -p larp-hle --lib -- settings:: firstperson:: --test-threads=1 *> "$w/logs/ui.log"
if($LASTEXITCODE){Get-Content "$w/logs/ui.log" -Tail 35;throw 'HLE'}
Get-Content "$w/logs/ui.log" -Tail 5
}
Set-Location $w
python -B launch_deps.py
if($LASTEXITCODE){throw 'deps'}
$env:CARGO_HOME="$w/launcher-deps"
cargo test --release -j1 --offline --manifest-path launcher-test/Cargo.toml -- --test-threads=1 *> logs/launcher.log
if($LASTEXITCODE){Get-Content logs/launcher.log -Tail 25;throw 'launcher'}
Get-Content logs/launcher.log -Tail 4
