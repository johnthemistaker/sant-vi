$ErrorActionPreference='Stop'
if(Get-Process vodka,larp,cargo,rustc -ea 0){throw 'Host ocupado'}
$env:CARGO_HOME='S:/Sant-VI-dev/vodka-20261210/cargo-home';$env:TEMP='S:/Sant-VI-dev/vodka-20261210/temp';$env:TMP=$env:TEMP
& 'C:/Users/joaop/.cargo/bin/cargo.exe' test --locked --offline --release -p larp-gpu --lib -- --test-threads=1
if($LASTEXITCODE){exit $LASTEXITCODE}
& 'C:/Users/joaop/.cargo/bin/cargo.exe' build --locked --offline --release -p larp --bin vodka
if($LASTEXITCODE){exit $LASTEXITCODE}
$warp=Join-Path $PSScriptRoot 'politicas-warp'
[void][IO.Directory]::CreateDirectory($warp)
$material='S:/Sant-VI-dev/vodka-20261210/evidencias/texheap-vram-20261210'
Copy-Item -LiteralPath "$material/validar-warp.ps1","$material/testar-texheap.cpp" -Destination $warp
& "$warp/validar-warp.ps1"
if($LASTEXITCODE){exit $LASTEXITCODE}
$commit=git rev-parse HEAD
& "$PSScriptRoot/empacotar-ab.ps1" -Braco profunda-politicas -Exe "$env:CARGO_TARGET_DIR/release/vodka.exe" -Commit $commit
if($LASTEXITCODE){exit $LASTEXITCODE}
$launch="$PSScriptRoot/baseline-jogo.ps1"
foreach($mask in 'off','pso','trim','ambas'){
  $switches=@{Pso=($mask -in 'pso','ambas');Trim=($mask -in 'trim','ambas')}
  $plan=& $launch -Braco profunda-politicas -Modelo70 -SemFG @switches | ConvertFrom-Json
  if(($plan.environment.LARP_PSO_RETAIN_SLOW -eq '1') -ne $switches.Pso -or
     ($plan.environment.LARP_TEXHEAP_TRIM_EMPTY -eq '1') -ne $switches.Trim){throw "Matriz incoerente: $mask"}
  $plan | ConvertTo-Json -Depth 7 | Set-Content -LiteralPath "$PSScriptRoot/politicas-$mask-seco.json"
}
exit 0