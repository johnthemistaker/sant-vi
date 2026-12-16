. "$PSScriptRoot\env.ps1"
cargo check --locked --offline --tests -p larp-gpu *> "$w\logs\check.log"
$rc=$LASTEXITCODE
Get-Content "$w\logs\check.log" |Select-String '^(error|warning)' -Context 0,6 | Select-Object -First 40
exit $rc
