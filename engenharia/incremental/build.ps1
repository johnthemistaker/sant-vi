param([ValidateSet('deps','test','release','check')]$Stage='test')
$ErrorActionPreference='Stop'
(Get-Process -Id $PID).PriorityClass='Idle'
$dir=$PSScriptRoot
$env:TMP=$env:TEMP="$dir/temp"
$env:CARGO_HOME='S:/Sant-VI-dev/vodka-20261210/cargo-home'
$env:RAYON_NUM_THREADS=$env:NUM_JOBS='1'
$env:PATH='C:/Users/joaop/.rustup/toolchains/1.98.1-x86_64-pc-windows-msvc/bin;'+$env:PATH
foreach($k in [Environment]::GetEnvironmentVariables().Keys){if($k -match '^(LARP_|SANT_|CLANCY_|DARNER_)'){[Environment]::SetEnvironmentVariable($k,$null,'Process')}}
$env:LARP_NVPROFILE_READONLY='1'
$env:VODKA_BUILD_ID="sant-incremental-$(git -C "$dir/src" rev-parse HEAD)"
$cmd=@{
 deps='cargo build --offline --locked --release -j1 -p larp-shader -p larp-pipeline'
 test='cargo test --offline --locked --release -j1 -p larp-gpu --lib --no-run'
 check='cargo check --offline --locked --release -j1 -p larp-gpu --tests'
 release='cargo build --offline --locked --release -j1 -p larp --bin vodka'
}[$Stage]
& "$dir/../../fase32-20261212/Validar/suporte/fila-pesada.ps1" -Frente I -Nome "incremental-$Stage" -Dir "$dir/src" -Comando $cmd -Saida "$dir/logs" -TargetDir "$dir/target" -EsperaMaxMin 2
exit $LASTEXITCODE


