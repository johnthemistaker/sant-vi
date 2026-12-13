$ErrorActionPreference='Stop'
& "$PSScriptRoot/executar-bench.ps1" -Candidate 'S:/Sant-VI-dev/vodka-20261210/profunda-copy' -Rotulo copy
if($LASTEXITCODE){exit $LASTEXITCODE}
& "$PSScriptRoot/executar-bench.ps1" -Candidate 'S:/Sant-VI-dev/vodka-20261210/profunda-table' -Rotulo table
if($LASTEXITCODE){exit $LASTEXITCODE}
$rustc='C:/Users/joaop/.cargo/bin/rustc.exe';$env:TEMP='S:/Sant-VI-dev/vodka-20261210/temp';$env:TMP=$env:TEMP
foreach($a in 'original','candidata'){
  $env:VODKA_PLANNER_RS="$PSScriptRoot/bench/$a-ab-copy/planner_extraido.rs"
  & $rustc +1.98.1 --edition=2024 -O "$PSScriptRoot/coordenacao/copy-oracle.rs" -o "$PSScriptRoot/oracle-$a.exe"
  if($LASTEXITCODE){exit $LASTEXITCODE}
  & "$PSScriptRoot/oracle-$a.exe"
  if($LASTEXITCODE){exit $LASTEXITCODE}
}
exit 0
