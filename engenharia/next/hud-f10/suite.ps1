. "$PSScriptRoot\env.ps1"
$env:TEMP=$env:TMP="C:\Sant-VI-dev\Next-build\temp\onda1c"
cargo test --locked --offline --lib --bins -p larp -p larp-gpu -p larp-hle -p larp-formats -p larp-game -- --test-threads=1 *> "$w\logs\suite.log"
$rc=$LASTEXITCODE
Get-Content "$w\logs\suite.log" |Select-String '^error|FAILED|^test result:'
exit $rc


