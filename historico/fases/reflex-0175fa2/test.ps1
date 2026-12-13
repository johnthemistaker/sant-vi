 . "$PSScriptRoot/check.ps1"
cargo test --locked --offline -j1 --release -p larp-gpu --lib --no-run *> "$work/logs/test-$rev.log"
if($LASTEXITCODE){Get-Content "$work/logs/test-$rev.log" -Tail 42;throw 'test build'}
$runner=Get-ChildItem "$root/target/release/deps/larp_gpu-*.exe"|Sort-Object LastWriteTime -Descending|Select-Object -First 1
Copy-Item $runner.FullName "$bin/runner.exe"
& "$bin/runner.exe" --test-threads=1 framewarp dlssfg:: dlss:: overlay:: *> "$work/logs/cpu-$rev.log"
Get-Content "$work/logs/cpu-$rev.log" -Tail 12
if($LASTEXITCODE){throw 'cpu'}
New-Item -ItemType Directory "$bin/latewarp" -Force|Out-Null
Copy-Item -LiteralPath $ref.file -Destination "$bin/latewarp/nvngx_latewarp.dll"
Confirm-ReflexFile "$bin/latewarp/nvngx_latewarp.dll"
Set-Location $bin
try{
 $proc=Start-Process -FilePath "$bin/runner.exe" -ArgumentList '--test-threads=1 --ignored --nocapture --exact framewarp::smoke::hardware' -PassThru -WindowStyle Hidden -RedirectStandardOutput "$work/logs/gpu-$rev.out" -RedirectStandardError "$work/logs/gpu-$rev.err"
 if(!$proc.WaitForExit(60000)){$proc.Kill($true);throw 'test deadline'}
 $proc.WaitForExit()
 Get-Content "$work/logs/gpu-$rev.out","$work/logs/gpu-$rev.err" -Tail 16
 if($proc.ExitCode -or !(Select-String -Quiet -Path "$work/logs/gpu-$rev.out" -Pattern '1 passed')){throw 'GPU test'}
}finally{if((Get-DrsHashes) -ne $before){throw 'DRS changed'};"DRS $(Get-DrsHashes)"}
