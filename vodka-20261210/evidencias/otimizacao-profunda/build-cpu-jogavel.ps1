#Requires -Version 7.5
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
& "$PSScriptRoot/empacotar-ab.ps1" -Braco profunda-cpu -Exe "$env:CARGO_TARGET_DIR/release/vodka.exe" -Commit $commit
if($LASTEXITCODE){exit $LASTEXITCODE}

$lab = 'C:/Sant-VI-dev/vodka-20261210'
$vereda = 'C:/Users/joaop/Projetos/Lancador'
. "$vereda/procedimento.ps1"
. "$vereda/save-isolado.ps1"
Confirmar-PCDisponivel
$slot = 'C:/Users/joaop/Projetos/Sant-VI/forks/vodka-0.4.15/data/7952987A'
$saves = (Get-Item -LiteralPath "$slot/saves").ResolveLinkTarget($true)
if(!$saves -or !$saves.Exists){throw 'Origem física do save indisponível'}
$instance = "$lab/instancias/profunda-cpu"
Copiar-DadosPartidaIsolada "$instance/data" $saves.FullName "$slot/storage" "$slot/settings.ini"
Confirmar-Caminho "$instance/temp"
[void][IO.Directory]::CreateDirectory("$instance/temp")
$plan = & "$lab/partida-vodka.ps1" -Braco profunda-cpu -Perfil uso | ConvertFrom-Json
if($plan.environment.LARP_FRAME_GENERATION -ne 'off' -or $plan.environment.LARP_DLSS_PRESET -ne 'K' -or
   $plan.environment.LARP_RESOLUTION -ne '1920x1080'){
    throw 'Perfil jogável divergiu'
}
$plan | ConvertTo-Json -Depth 6 > "$PSScriptRoot/profunda-cpu-jogavel-seco.json"
exit 0
