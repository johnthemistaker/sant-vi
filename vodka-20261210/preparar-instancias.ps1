#Requires -Version 7.5
$ErrorActionPreference = 'Stop'
$lab = $PSScriptRoot
$original = 'C:\Users\joaop\Projetos\Sant-VI\forks\vodka-0.4.15'
$vereda = 'C:\Users\joaop\Projetos\Lancador'
. (Join-Path $vereda 'procedimento.ps1')
. (Join-Path $vereda 'save-isolado.ps1')
Confirmar-PCDisponivel
Confirmar-Caminho $lab
$disk = Get-Volume -DriveLetter S
if ($disk.SizeRemaining -lt 20GB) { throw 'Espaço insuficiente em S: para duas cópias do cache e folga de teste.' }
$baseExe = Join-Path $original 'bin/vodka.exe'
$probeExe = Join-Path $lab 'target/release/vodka.exe'
$baseHash = '5D7F415B2933959000E3BB770FF28A224E29A722F0960BCFF1AC74A4D5738ED0'
$probeHash = '9E8231618ECD00369E1F957F2D0525359D603EFB4612E48DA1C2377D616D5F5D'
if ((Hash-Arquivo $baseExe) -cne $baseHash -or (Hash-Arquivo $probeExe) -cne $probeHash) {
    throw 'Binário de origem divergente.'
}
$gameTitle = 'C:\Users\joaop\Projetos\Sant-VI\gta-6\GTA6.Xbox.v1.0.2.1\game_scarlett_master.exe'
$gameHash = Hash-Arquivo $gameTitle
$slot = Join-Path $original 'data/7952987A'
$physicalSave = (Get-Item -LiteralPath (Join-Path $slot 'saves')).ResolveLinkTarget($true)
if (!$physicalSave -or ![IO.Directory]::Exists($physicalSave.FullName)) { throw 'Origem física dos saves indisponível.' }
$settings = Join-Path $slot 'settings.ini'

function Semear-Arvore([string]$Origem, [string]$Destino, [string[]]$Exclusoes = @()) {
    Confirmar-Caminho $Origem
    Confirmar-Caminho $Destino
    $flags = @('/E','/XJ','/MT:8','/R:1','/W:1','/NFL','/NDL','/NJH','/NJS','/NP')
    & robocopy $Origem $Destino @flags @Exclusoes
    if ($LASTEXITCODE -ge 8) { throw "Falha ao copiar $Origem ($LASTEXITCODE)." }
    & robocopy $Origem $Destino @flags @Exclusoes /L
    if ($LASTEXITCODE -ne 0) { throw "Conferência de cópia divergiu em $Destino ($LASTEXITCODE)." }
}

foreach ($arm in 'A-original','B-sonda') {
    $instance = Join-Path $lab "instancias/$arm"
    if (Test-Path -LiteralPath $instance) { throw "Instância já existe: $instance" }
}
foreach ($arm in 'A-original','B-sonda') {
    $instance = Join-Path $lab "instancias/$arm"
    $cacheOrigin = Join-Path $original 'cache'
    $cacheDest = Join-Path $instance 'cache'
    $binDest = Join-Path $instance 'bin'
    $sourceBin = Join-Path $original 'bin'
    Write-Host "Preparando $arm"
    foreach ($name in 'shaders','pipelines','dstorage') {
        Semear-Arvore (Join-Path $cacheOrigin $name) (Join-Path $cacheDest $name)
    }
    Semear-Arvore $sourceBin $binDest @('/XF','vodka.exe')
    $source = if ($arm -ceq 'A-original') { $baseExe } else { $probeExe }
    $hash = if ($arm -ceq 'A-original') { $baseHash } else { $probeHash }
    $exe = Join-Path $binDest 'vodka.exe'
    Copy-Item -LiteralPath $source -Destination $exe
    if ((Hash-Arquivo $exe) -cne $hash) { throw "Cópia do binário divergiu em $arm." }

    Copiar-DadosPartidaIsolada (Join-Path $instance 'data') $physicalSave.FullName (Join-Path $slot 'storage') $settings
    New-Item -ItemType Directory -Path (Join-Path $instance 'temp') | Out-Null
    $profile = [ordered]@{
        exe_sha256 = $hash
        title = $gameTitle
        title_sha256 = $gameHash
        settings_seed_sha256 = (Hash-Arquivo $settings)
        cache_seed = $cacheOrigin
        base_commit = '7c48fd881afb6aaca5a5056d15de48be23c5f0e1'
        diagnostic_commit = if ($arm -ceq 'B-sonda') { 'd1f6f97d67b2cafe3c3d7cc8f804d75ed93da30d' } else { $null }
    }
    $profile | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $instance 'origem.json') -Encoding utf8
}

