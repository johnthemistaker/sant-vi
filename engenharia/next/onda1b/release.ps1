. "$PSScriptRoot\env.ps1"
if(!(Get-Process vodka,game_scarlett_master -ErrorAction Ignore)) {
 (Get-Process -Id $PID).PriorityClass='BelowNormal'
 $env:CARGO_BUILD_JOBS='3'
}
if((git status --porcelain)){throw 'source tree dirty'}
$env:VODKA_BUILD_ID |Set-Content "$v\build-id.txt"
cargo build --release --locked -p larp --bin vodka *> "$v\release.log"
$code=$LASTEXITCODE
Get-Content "$v\release.log" -Tail 18
exit $code