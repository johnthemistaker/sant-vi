param([scriptblock]$Task)
$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
if ((Get-Content -LiteralPath 'C:/ReC-relatorios/_work/orq/lock-pesado.txt' -Raw) -notmatch "(?m)^pid=$PID\s*$") {throw 'missing queue lock'}
if (Get-Process -Name cargo,rustc,larp,vodka,clancy,vereda -ErrorAction SilentlyContinue){throw 'occupied'}
if ((Get-PSDrive S).Free -lt 12GB){throw 'disk space'}
$env:CARGO_HOME='S:/Sant-VI-dev/vodka-20261210/cargo-home'
$env:CARGO_TARGET_DIR="$lab/target"
$env:TEMP=$env:TMP="$lab/temp"
$env:PATH='C:/Users/joaop/.cargo/bin;'+$env:PATH
& $Task
exit $LASTEXITCODE
