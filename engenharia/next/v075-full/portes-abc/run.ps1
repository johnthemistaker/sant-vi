param([string]$log,[string]$command)
$ErrorActionPreference='Stop'
Set-Location 'S:\Sant-VI-dev\engenharia\next\src'
$env:CARGO_TARGET_DIR='S:\Sant-VI-dev\engenharia\next\temp\build-abc-20261216'
if ($log -eq "release") { $env:TEMP=$env:TMP=$env:CARGO_TARGET_DIR }
$env:DXC='C:\Program Files (x86)\Windows Kits\10\bin\10.0.26100.0\x64\dxc.exe'
$env:RUSTFLAGS='-C target-cpu=native'
$env:CARGO_BUILD_JOBS='4'
(Get-Process -Id $PID).PriorityClass='BelowNormal'
if (Get-Process SantVi,vodka -ErrorAction Ignore) {
  (Get-Process -Id $PID).PriorityClass='Idle'
  $env:CARGO_BUILD_JOBS='2'
}
if ($log -eq 'release') {
  if (git status --porcelain) { throw 'Dirty tree' }
  $env:VODKA_BUILD_ID="sant-next-$(git rev-parse HEAD)"
  $env:CARGO_PROFILE_RELEASE_CODEGEN_UNITS='1'
  $env:CARGO_PROFILE_RELEASE_LTO='fat'
  $env:CARGO_PROFILE_RELEASE_OPT_LEVEL='3'
}
if ($log -eq 'compat') {
  $env:VODKA_SHADER_REPLACE_DIR=Join-Path $env:CARGO_TARGET_DIR 'compat'
  $env:PSModulePath="$env:SystemRoot\System32\WindowsPowerShell\v1.0\Modules;$env:ProgramFiles\WindowsPowerShell\Modules"
}
$env:RUST_TEST_THREADS="1"
$env:CARGO_PROFILE_TEST_DEBUG="0"
$arguments=$command -split ' '
$ErrorActionPreference='Continue'
& cargo @arguments *> "$PSScriptRoot\$log.log"
$code=$LASTEXITCODE
Get-Content "$PSScriptRoot\$log.log" -Tail 14
exit $code


