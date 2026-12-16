. "$PSScriptRoot\env.ps1"
Set-Location $v
$d="$env:CARGO_TARGET_DIR\debug"
rustc --edition=2024 -O "$v\multi.rs" -L "dependency=$d\deps" --extern "windows=$d\deps\libwindows-ea9ae58d00c6e82f.rlib" -L "native=$d\build\larp-gpu-0270f7e20a35cd29\out" -l static=larp_d3d12ma -l dxguid -l d3d12 -l dxgi -o "$v\multi.exe" *> "$v\multi-build.log"
if($LASTEXITCODE){Get-Content "$v\multi-build.log" -Tail 20;throw 'build'}
foreach($seed in 1234,1827,9543,6091,99565){
 foreach($b in $(if($seed%2){32,64}else{64,32})){
  if((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory -lt 4500000){throw 'RAM'}
  & "$v\multi.exe" $b $seed > "$v\multi-$seed-$b.log"
  if($LASTEXITCODE){throw 'WARP'}
  Get-Content "$v\multi-$seed-$b.log" -Tail 1
 }
}
