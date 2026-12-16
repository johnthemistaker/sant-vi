. "$PSScriptRoot\env.ps1"
$env:TEMP=$env:TMP="C:\Sant-VI-dev\Next-build\temp\onda1c"
[void][IO.Directory]::CreateDirectory($env:TEMP)
$env:CARGO_BUILD_JOBS='4'
(Get-Process -Id $PID).PriorityClass='BelowNormal'
cargo test --locked --offline --lib --bins -p larp -p larp-gpu -p larp-hle -p larp-formats -- --test-threads=1 *> "$v\all-final.log"
$rc=$LASTEXITCODE
Get-Content "$v\all-final.log"|Select-String '(^test result:|^error|\.\.\. FAILED)' |ForEach-Object {$_.Line}|Select-Object -Last 15
if($rc){exit $rc}
$gpu=([regex]::Match((Get-Content "$v\all-final.log" -Raw),'Running unittests [^\r\n]*\(([^()]+larp_gpu-[a-f0-9]+\.exe)\)')).Groups[1].Value
if(!(Test-Path -LiteralPath $gpu)){throw 'missing gpu test binary'}
$gpu|Set-Content "$v\gpu-exe.txt"
& $gpu --ignored wave1c_mirror_warp --nocapture *> "$v\warp.log"
Get-Content "$v\warp.log" -Tail 20
exit $LASTEXITCODE
