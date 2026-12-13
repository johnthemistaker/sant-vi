$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
python -B identity.py
if($LASTEXITCODE){exit $LASTEXITCODE}
$dep="$PSScriptRoot/target/release/deps"
$extra=@()
foreach($crate in 'larp_shader','windows','tracing','blake3'){
 $rlib=Get-ChildItem -LiteralPath $dep -Filter "lib$crate-*.rlib"|Sort-Object Length |Select-Object -First 1
 $extra+='--extern'
 $extra+="$crate=$($rlib.FullName)"
}
& "C:/Users/joaop/.rustup/toolchains/1.98.1-x86_64-pc-windows-msvc/bin/rustc.exe" --edition 2024 -L "dependency=$dep" -C opt-level=2 -C lto=thin @extra identity.rs -o "C:/Sant-VI-dev/pso-20261211/identity.exe"
if($LASTEXITCODE){exit $LASTEXITCODE}
& "C:/Sant-VI-dev/pso-20261211/identity.exe"
exit $LASTEXITCODE

