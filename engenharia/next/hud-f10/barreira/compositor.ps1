. "$PSScriptRoot\env.ps1"
$deps="$env:CARGO_TARGET_DIR\debug\deps"
Set-Location "$PSScriptRoot\temp"
rustc --edition 2024 --test -C target-cpu=native -C link-arg=/EXPORT:D3D12SDKVersion,DATA -C link-arg=/EXPORT:D3D12SDKPath,DATA -L "dependency=$deps" --extern "windows=$deps\libwindows-b20ed82e4202905d.rlib" --extern "tracing=$deps\libtracing-7104016a61add790.rlib" compositor.rs -o compositor.exe
if($LASTEXITCODE){throw 'rustc'}
foreach($opt in '0','1'){
 $env:SANT_TEST_NVIDIA=$opt
 foreach($mode in 'new'){
 if($mode -eq 'old'){$env:SANT_OLD='1'}else{$env:SANT_OLD=$null}
 & .\compositor.exe --ignored --nocapture *> "$PSScriptRoot\logs\compositor-$mode-$opt.log"
 $code=$LASTEXITCODE
 Get-Content "$PSScriptRoot\logs\compositor-$mode-$opt.log" -Tail 18
 if($code){throw 'probe'}
 }
}

