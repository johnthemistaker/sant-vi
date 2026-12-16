$ErrorActionPreference='Stop'
$env:PATH='C:\Users\joaop\.rustup\toolchains\1.98.1-x86_64-pc-windows-msvc\bin;'+$env:PATH
$env:CARGO_HOME='S:\Sant-VI-dev\vodka-20261210\cargo-home'
$env:CARGO_TARGET_DIR='C:\Sant-VI-dev\Next-build\target'
$env:TMP=$env:TEMP='C:\Sant-VI-dev\Next-build\temp'
$env:RUSTFLAGS='-C target-cpu=native'
$env:CARGO_PROFILE_RELEASE_CODEGEN_UNITS='1'
$env:CARGO_PROFILE_RELEASE_LTO='fat'
$env:CARGO_PROFILE_RELEASE_OPT_LEVEL='3'
$env:CARGO_PROFILE_TEST_DEBUG='0'
$env:CARGO_BUILD_JOBS='5'
$env:CARGO_NET_OFFLINE='true'
foreach($key in [Environment]::GetEnvironmentVariables().Keys){if($key -match '^(LARP_|SANT_|CLANCY_|DARNER_)'){[Environment]::SetEnvironmentVariable($key,$null,'Process')}}
Set-Location "$PSScriptRoot\..\src"
$env:VODKA_BUILD_ID="sant-next-$(git rev-parse HEAD)"

$env:SANT_VIDEO_BASE="bafb5076c14e0b80e7fe11c1689f869877a97956"
