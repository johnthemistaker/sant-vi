param(
    [Parameter(Mandatory)][ValidateSet('profunda-ref','profunda-opt','profunda-politicas','profunda-churn','profunda-shadows','profunda-pool','profunda-rtfix','profunda-cpu')][string]$Braco,
    [Parameter(Mandatory)][string]$Exe,
    [Parameter(Mandatory)][string]$Commit
)
$ErrorActionPreference='Stop'
. 'C:/Users/joaop/Projetos/Lancador/procedimento.ps1'
Confirmar-PCDisponivel
$lab='C:\Sant-VI-dev\vodka-20261210'
$dest="$lab\instancias\$Braco"
$stock="$lab\instancias\A-original"
Confirmar-Caminho $dest
if(Test-Path -LiteralPath $dest){throw "Instância já existente: $dest"}
$opts=@('/E','/XJ','/R:1','/W:1','/NFL','/NDL','/NJH','/NJS','/NP','/XF','vodka.exe')
robocopy "$stock\bin" "$dest\bin" @opts
if($LASTEXITCODE -ge 8){throw "Falha ao copiar SDKs/dependências ($LASTEXITCODE)"}
robocopy "$stock\bin" "$dest\bin" @opts /L
if($LASTEXITCODE -ne 0){throw 'SDKs/dependências divergiram na cópia'}
Copy-Item -LiteralPath $Exe -Destination "$dest\bin\vodka.exe"
$hash=Hash-Arquivo $Exe
if($hash -cne (Hash-Arquivo "$dest\bin\vodka.exe")){throw 'SHA do binário divergiu'}
$desc=Get-Content -LiteralPath "$stock\origem.json" -Raw | ConvertFrom-Json
$desc.exe_sha256=$hash
$desc|Add-Member -NotePropertyName benchmark_commit -NotePropertyValue $Commit
$desc|ConvertTo-Json -Depth 4|Set-Content -LiteralPath "$dest\origem.json" -Encoding utf8
Get-ChildItem -LiteralPath "$dest/bin" -Recurse -File|Get-FileHash|Export-Csv -LiteralPath "$PSScriptRoot/$Braco-sdk-sha256.csv" -Encoding utf8
$plan=& "$PSScriptRoot/baseline-jogo.ps1" -Braco $Braco -Modelo70 | ConvertFrom-Json
if($plan.environment.LARP_DLSS_PRESET -ne 'K' -or $plan.environment.LARP_FRAME_GENERATION -ne '2x' -or $plan.environment.LARP_TITLE_PRESENT_RAW -ne '1'){throw 'Perfil instrumentado divergiu'}
$plan|ConvertTo-Json -Depth 6|Set-Content -LiteralPath "$PSScriptRoot/$Braco-plano-seco.json" -Encoding utf8
"$Braco $hash"
exit 0

