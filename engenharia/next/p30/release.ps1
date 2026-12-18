$ErrorActionPreference='Stop'
. "$PSScriptRoot\env-a.ps1"
$env:CARGO_TARGET_DIR="$PSScriptRoot\release-target"
$env:CARGO_BUILD_JOBS='4'
$env:RUSTFLAGS='-C target-cpu=native'
if((git status --porcelain) -or (git branch --show-current) -ne 'sant/p30'){throw 'wrong branch or working tree'}
$env:VODKA_BUILD_ID="sant-next-$(git rev-parse HEAD)"
$owner="sant-p30:$PID $env:VODKA_BUILD_ID $([guid]::NewGuid())"
$lock='C:\Users\joaop\Projetos\Sant-VI\ReC-relatorios\_work\orq\lock-pesado.txt'
$f=[IO.File]::Open($lock,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::Read)
try{
 $bytes=[Text.Encoding]::UTF8.GetBytes($owner)
 $f.Write($bytes,0,$bytes.Length)
 $f.Flush($true)
 $f.Dispose()
 $env:VODKA_BUILD_ID|Set-Content "$PSScriptRoot\build-id.txt"
 "$owner $(Get-Date -Format o) $env:CARGO_PROFILE_RELEASE_LTO $env:CARGO_PROFILE_RELEASE_CODEGEN_UNITS $env:RUSTFLAGS $env:SANT_P30_BASE"|Set-Content "$PSScriptRoot\release-state.txt"
 cargo build --locked --offline --release -p larp --bin SantVi -j 4 *> "$PSScriptRoot\release.log"
 $rc=$LASTEXITCODE
 "exit=$rc $(Get-Date -Format o)"|Add-Content "$PSScriptRoot\release-state.txt"
 if($rc){throw "cargo build exit $rc"}
 Get-FileHash "$env:CARGO_TARGET_DIR\release\SantVi.exe"|Format-List|Out-File "$PSScriptRoot\release-hash.txt"
}finally{
 $f.Dispose()
 if([IO.File]::Exists($lock) -and [IO.File]::ReadAllText($lock) -ceq $owner){Remove-Item -LiteralPath $lock}
}
