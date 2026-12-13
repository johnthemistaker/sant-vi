param([switch]$SkipBench)
. "$PSScriptRoot/env.ps1"
Set-Location $w
Assert-FreeQueue
rustc --edition 2024 -O --test ring_test.rs -o target/ring.exe
if($LASTEXITCODE){throw 'ring compile'}
./target/ring.exe *> logs/ring.log
if($LASTEXITCODE){throw 'ring'}
$lib=(Get-ChildItem target/release/deps/libblake3-*.rlib|Sort-Object LastWriteTime -Descending|Select-Object -First 1).FullName
rustc --edition 2024 -O -C lto=fat -L dependency=target/release/deps --extern "blake3=$lib" ../investigacao-30/hash30.rs -o target/identity.exe
if($LASTEXITCODE){throw 'identity compile'}
foreach($name in 'sites','test_analyze','dense','strata','aa','pressure'){
    if($SkipBench -and $name -in 'aa','pressure'){continue}
    Assert-FreeQueue
    $ErrorActionPreference='Continue'
    python -B "$name.py" *> "logs/$name.log"
    $rc=$LASTEXITCODE
    $ErrorActionPreference='Stop'
    if($rc){Get-Content "logs/$name.log" -Tail 30;throw $name}
    Write-Output "$name OK"
}
