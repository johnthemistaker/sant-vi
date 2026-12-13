param([ValidateSet('profunda-churn','profunda-shadows','profunda-pool','profunda-rtfix')][string]$Braco='profunda-churn')
$ErrorActionPreference = 'Stop'
if(Get-Process vodka,larp,cargo,rustc -ErrorAction SilentlyContinue){throw 'Host ocupado'}
$env:CARGO_HOME = 'S:/Sant-VI-dev/vodka-20261210/cargo-home'
$env:TEMP = 'S:/Sant-VI-dev/vodka-20261210/temp'
$env:TMP = $env:TEMP
$cargo = 'C:/Users/joaop/.cargo/bin/cargo.exe'
& $cargo test --locked --offline --release -p larp-gpu --lib -- --test-threads=1
if($LASTEXITCODE){exit $LASTEXITCODE}
& $cargo build --locked --offline --release -p larp --bin vodka
if($LASTEXITCODE){exit $LASTEXITCODE}
$commit = git rev-parse HEAD
& "$PSScriptRoot/empacotar-ab.ps1" -Braco $Braco -Exe "$env:CARGO_TARGET_DIR/release/vodka.exe" -Commit $commit
if($LASTEXITCODE){exit $LASTEXITCODE}
$dry = & "$PSScriptRoot/baseline-jogo.ps1" -Braco $Braco -Modelo70 -SemFG -Churn | ConvertFrom-Json
if($dry.environment.LARP_MEM_LOG -ne '1' -or $dry.environment.LARP_MIP_CHURN -ne '1'){throw 'Sonda desativada no plano seco'}
$dry | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath "$PSScriptRoot/$Braco-churn-plano-seco.json"
exit 0
