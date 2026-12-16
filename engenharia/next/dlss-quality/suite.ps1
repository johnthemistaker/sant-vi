. "$PSScriptRoot\env.ps1"
cargo test --locked --offline --lib --bins -p larp -p larp-gpu -p larp-hle -p larp-formats -p larp-game -- --test-threads=1 *> "$w\logs\suite.log"
$rc=$LASTEXITCODE
Get-Content "$w\logs\suite.log" |Select-String '^error|FAILED|panicked|^test result:'
exit $rc
