$ErrorActionPreference='Stop'
& "$PSScriptRoot/executar-bench.ps1" -Control 'S:/Sant-VI-dev/vodka-20261210/profunda-copy' -Candidate 'S:/Sant-VI-dev/vodka-20261210/profunda-opt' -Rotulo scratch
if($LASTEXITCODE){exit $LASTEXITCODE}
& "$PSScriptRoot/executar-bench.ps1" -Candidate 'S:/Sant-VI-dev/vodka-20261210/profunda-opt' -Rotulo acumulado
if($LASTEXITCODE){exit $LASTEXITCODE}
$env:TEMP='S:/Sant-VI-dev/vodka-20261210/temp';$env:TMP=$env:TEMP
$env:VODKA_PLANNER_RS="$PSScriptRoot/bench/candidata-ab-acumulado/planner_extraido.rs"
& 'C:/Users/joaop/.cargo/bin/rustc.exe' +1.98.1 --edition=2024 -O "$PSScriptRoot/coordenacao/copy-oracle.rs" -o "$PSScriptRoot/oracle-acumulado.exe"
if($LASTEXITCODE){exit $LASTEXITCODE}
& "$PSScriptRoot/oracle-acumulado.exe"
exit $LASTEXITCODE
