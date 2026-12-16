. "$PSScriptRoot\env.ps1"
if(git status --porcelain){throw 'Árvore alterada'}
$env:VODKA_BUILD_ID | Set-Content "$w\logs\build-id.txt"
cargo build --locked --offline --release -p larp --bin SantVi *> "$w\logs\release.log"
$rc=$LASTEXITCODE
Get-Content "$w\logs\release.log" -Tail 14
exit $rc
