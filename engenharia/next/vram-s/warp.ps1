. "$PSScriptRoot\env.ps1"
Set-Location $v
$d="$env:CARGO_TARGET_DIR\debug"
rustc --edition=2024 -O "$v\warp.rs" -L "dependency=$d\deps" --extern "windows=$d\deps\libwindows-ea9ae58d00c6e82f.rlib" -L "native=$d\build\larp-gpu-0270f7e20a35cd29\out" -l static=larp_d3d12ma -l dxguid -l d3d12 -l dxgi -o "$v\warp.exe" *> "$v\warp-build.log"
if($LASTEXITCODE){Get-Content "$v\warp-build.log" -Tail 20;throw 'build'}
foreach($b in 64,32,32,64) {
    & "$v\warp.exe" $b > "$v\warp-$b.log"
    if($LASTEXITCODE){throw "warp $b"}
    Get-Content "$v\warp-$b.log" -Tail 1
}