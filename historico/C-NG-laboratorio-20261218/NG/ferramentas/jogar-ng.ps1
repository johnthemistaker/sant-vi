[CmdletBinding()]
param(
    [ValidateSet('baseline','c1')][string]$Braco = 'c1',
    [string]$Pacote,
    [ValidateSet('leve','diagnostico')][string]$Modo = 'leve',
    [ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9_-]*$')][string]$CacheIdentidade,
    [string]$Shaders,
    [switch]$SemPresentMon,
    [switch]$DryRun,
    [ValidateRange(1,10)][int]$BootMinutos
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'dados-ng.ps1')
. (Join-Path $PSScriptRoot 'coleta-ng.ps1')
Assert-NgStandardUser

$ng = $script:NgRoot
$protocol = 'C:\ReC-relatorios\_work\orq'
$lockFile = Join-Path $protocol 'lock-pesado.txt'
$lockText = Get-Content -LiteralPath $lockFile -Raw -ErrorAction SilentlyContinue
$ownQueue = $lockText -match "(?m)^pid=$PID\s*$" -and $lockText -match '(?m)^owner=sant-vi-ng-c1-[AI]'
if (-not $DryRun) {
    if ($BootMinutos -and -not $ownQueue) { throw 'Boot de fumaça requer a fila pesada da rodada.' }
    if (-not $ownQueue -and ((-not (Test-Path (Join-Path $protocol 'pausa-fila.txt'))) -or (Test-Path $lockFile))) {
        throw 'Pause a fila com pausar-fila.cmd e espere a trava ser liberada antes de jogar.'
    }
    $running = @(Get-Process larp,leonida,leonida_sm,victory,darner,cargo,rustc,'sant-vi-ng*' -ErrorAction SilentlyContinue)
    if ($running) { throw "Já há atividade pesada: $($running.ProcessName -join ', ')." }
    if ((Get-PSDrive C).Free -lt 15GB) { throw 'C: precisa de pelo menos 15 GiB livres.' }
}
if (-not $Pacote) {
    if ($Braco -eq 'baseline') { $Pacote = Join-Path $ng 'pacotes\baseline-local-5302f7e' }
    else {
        $packages = @(Get-ChildItem -LiteralPath (Join-Path $ng 'pacotes') -Directory -Filter 'ng-c1-*')
        if ($packages.Count -ne 1) { throw 'O atalho c1 exige um único pacote ng-c1-*. Selecione a pasta com -Pacote.' }
        $Pacote = $packages[0].FullName
    }
}
$package = (Resolve-Path -LiteralPath $Pacote).Path
$bin = Join-Path $package $(if ($Modo -eq 'leve') { 'bin' } else { 'bin-diag' })
$exe = (Get-Item -LiteralPath (Join-Path $bin 'larp.exe')).FullName
$build = Get-Content -LiteralPath (Join-Path $package 'BUILD.txt') -Raw
if ($build -notmatch '(?im)^commit\s*:\s*([0-9a-f]{7,40})\b') { throw 'BUILD.txt precisa informar o commit em uma linha "commit: SHA".' }
$commit = $Matches[1]
$legacy = $commit.StartsWith('5302f7e')
$arm = if ($PSBoundParameters.ContainsKey('Pacote') -and -not $PSBoundParameters.ContainsKey('Braco')) {
    (Split-Path $package -Leaf) -replace '[^\w.-]', '_'
} else { $Braco }
$smicli = (Get-Command nvidia-smi.exe -CommandType Application | Select-Object -First 1).Source
$adapter = @(& $smicli '--query-gpu=index,name,driver_version,pci.bus_id' '--format=csv,noheader')
if ($LASTEXITCODE -or -not $adapter.Count) { throw 'nvidia-smi não informou o adaptador e a versão do driver.' }
if (-not $Shaders) { $Shaders = Join-Path $bin 'shader-replace' }
$shaderDir = (Get-Item -LiteralPath $Shaders).FullName
$shaderManifest = @(Get-NgTree $shaderDir)
if (-not ($shaderManifest -match '\.dxil$')) { throw "Nenhum .dxil em $shaderDir" }
if (-not $CacheIdentidade) {
    if ($legacy) { $CacheIdentidade = 'baseline-5302f7e' }
    else {
        $hashId = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes(($adapter -join '|'))))
        $CacheIdentidade = "$($commit.Substring(0,[Math]::Min(12,$commit.Length)))-$($hashId.Substring(0,12))-series-s-$Modo"
    }
    if ($PSBoundParameters.ContainsKey('Shaders')) {
        $shaderId = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes(($shaderManifest -join '|'))))
        $CacheIdentidade += "-shaders-$($shaderId.Substring(0,12))"
    }
}
$cache = Join-Path $ng "dados\cache\$CacheIdentidade"
$ready = 'C:\ReC-relatorios\_work\sant-vi-ng-c1-20261205\frente-B\CACHE-PRONTO.txt'
if ($BootMinutos -and ((-not (Test-Path -LiteralPath $cache)) -or $CacheIdentidade -ne 'baseline-5302f7e' -or
        (-not (Test-Path -LiteralPath $ready)))) {
    throw 'Boot de fumaça bloqueado até a Frente B declarar pronto o cache baseline-5302f7e.'
}
$title = (Get-Item -LiteralPath (Join-Path (Split-Path -Parent $ng) 'gta-6\GTA6.Xbox.v1.0.2.1\game_scarlett_master.exe')).FullName
$runId = "$arm-$Modo-$(Get-Date -Format 'yyyyMMdd-HHmmss-fff')"
$run = Join-Path $ng "medicoes\$runId"
$gameData = Join-Path $ng "dados\partidas\$runId\data"
$flags = if ($Modo -eq 'leve') { 'cargo build --release -p larp' } else { 'cargo build --profile diag -p larp --features diagnostics' }
$commandPattern = if ($Modo -eq 'leve') { '(?:--release|--profile\s+release)\b' } else { '--profile\s+diag\b' }
$declared = @([regex]::Matches($build, '(?im)\bcargo\s+build[^\r\n;]*') | Where-Object Value -Match $commandPattern)
$declaredFlags = if ($declared) { $declared[0].Value.Trim() } else { $null }
$runtimeEnv = [ordered]@{
    LARP_DATA_DIR = $gameData
    LARP_CACHE_DIR = $cache
    LARP_RESOLUTION = '1920x1080'
    LARP_UPSCALER = 'dlss'
    LARP_UPSCALER_SCALE = $(if ($legacy) { '0.667' } else { 'quality' })
    LARP_FRAME_GENERATION = 'off'
    LARP_REFLEX = 'off'
    LARP_TEXTURE_DETAIL = 'full'
    LARP_FRAME_RATE = '60'
    LARP_DSTORAGE_CACHE_GB = '4'
    LARP_DLSS_PATH = (Join-Path $bin 'dlss')
    LARP_FSR_PATH = (Join-Path $bin 'fsr')
    LARP_SHADER_REPLACE = $shaderDir
    LARP_LOG = $(if ($Modo -eq 'leve') { 'info' } else { 'info,larp=debug' })
}
if (-not $legacy) { $runtimeEnv.LARP_MEASUREMENT_DIR = $run }
$launchArgs = @('run', ('"{0}"' -f $title), '--execute', '--console', 'series-s', '--', '-skipToIIS')
if ($DryRun) {
    [ordered]@{ executavel=$exe; commit=$commit; modo=$Modo; ambiente=$runtimeEnv; argumentos=$launchArgs; medida=$run } | ConvertTo-Json -Depth 4
    exit 0
}
if (-not $SemPresentMon) {
    $pmVersion = Get-NgPresentMon
    if (Get-Process PresentMon*,FrameView* -ErrorAction SilentlyContinue) { throw 'Possível captura dupla. Termine FrameView/PresentMon antes de iniciar.' }
}
$null = New-Item -ItemType Directory -Path $run
$null = New-Item -ItemType Directory -Path (Split-Path -Parent $gameData)
$saveBase = Initialize-NgSaveBase
Copy-Item -LiteralPath (Join-Path $saveBase 'data') -Destination $gameData -Recurse
$seed = @(Get-Content -LiteralPath (Join-Path $saveBase 'MANIFESTO.sha256'))
if (($seed -join '|') -cne (@(Get-NgTree $gameData) -join '|')) { throw "Cópia da partida diverge do manifesto. $gameData" }
$before = @(Get-NgIntocados)
if (-not ($before -like 'perfil-nvidia|*') -or -not ($before -like 'saves-sant-vi|*') -or -not ($before -like 'saves-cnf|*')) {
    throw 'A conferência de integridade exige hashes dos saves e dos arquivos do perfil NVIDIA.'
}
@('ANTES') + $before | Set-Content -LiteralPath (Join-Path $run 'intocados.txt')
$python = (Get-Command python.exe -CommandType Application | Select-Object -First 1).Source
$nvReader = Join-Path $script:CnfRoot 'ferramentas\nvdrs.py'
$nvSnapshot = Join-Path $run 'perfil-nvidia.json'
& $python -I -X utf8 $nvReader inspecionar --json $nvSnapshot | Out-Null
if ($LASTEXITCODE) { throw 'A leitura do perfil NVIDIA falhou.' }
$nv = Get-Content -LiteralPath $nvSnapshot -Raw | ConvertFrom-Json
$appOption = $nv.executaveis.'larp.exe'.opcao_0x001ABC0F
$globalOption = $nv.perfil_global.opcao
# Desde 06/12/2026 ~11:10 a condição adotada para as comparações é o perfil "CNF teste - shader heap 1 GiB" (só larp.exe,
# 0x001ABC0F = 0x40000000) e o global no padrão. Registro: C:\ReC-relatorios\_work\sant-vi-ng-c2-impl-20261206\perfil-nvidia-20261206.
if ($nv.executaveis.'larp.exe'.perfil -ne 'CNF teste - shader heap 1 GiB' -or $appOption.onde -ne 'perfil' -or
    $appOption.valor -ne '0x40000000' -or ($globalOption -and $globalOption.valor -ne $globalOption.predefinido)) {
    throw 'O perfil NVIDIA de larp.exe não é o adotado (0x001ABC0F = 0x40000000 no perfil próprio, global no padrão). Confira perfil-nvidia.json.'
}
$shaderManifest | Set-Content -LiteralPath (Join-Path $run 'shaders.sha256')
$hash = (Get-FileHash -LiteralPath $exe).Hash
@("executavel=$exe", "sha256=$hash", "commit=$commit", "flags_declaradas_no_build=$declaredFlags", "flags_esperadas=$flags", "adaptador_driver=$($adapter -join ' | ')",
    "shaders=$shaderDir", "shaders_manifesto_sha256=$((Get-FileHash -LiteralPath (Join-Path $run 'shaders.sha256')).Hash)",
    "argumentos=$($launchArgs -join ' ')") | Set-Content -LiteralPath (Join-Path $run 'executavel.txt')
$null = New-Item -ItemType Directory -Path $cache -Force
$config = [ordered]@{
    braco = $arm; modo = $Modo; pacote = $package; commit = $commit; executavel_sha256 = $hash
    build_flags_declaradas = $declaredFlags; build_flags_esperadas = $flags; driver_adaptadores_nvidia_smi = $adapter
    save_base = $saveBase; dados = $gameData; cache = $cache; cache_identidade = $CacheIdentidade
    cache_bytes_antes = (Get-ChildItem -LiteralPath $cache -Recurse -File | Measure-Object Length -Sum).Sum
    argumentos = $launchArgs; ambiente = $runtimeEnv; qpc_frequencia = [Diagnostics.Stopwatch]::Frequency
    pedido = [ordered]@{ render = '1280x720'; output = '1920x1080'; upscaler = 'dlss'; mode = 'quality'; fg = 0; reflex = 'off'; rt = 'hardware' }
    console_pedido = 'Xbox Series S'; frame_rate_pedido = 60; dstorage_cache_gib_pedido = 4
    efetivo = @(); falhas = @(); presentmon = 'pendente'; presentmon_versao = $pmVersion
}
$configPath = Join-Path $run 'config.json'
function Save-Config { $config | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $configPath }

if (-not ('SantVINgWindow' -as [type])) {
    Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class SantVINgWindow {
    [DllImport("user32.dll", EntryPoint = "PostMessageW")]
    [return: MarshalAs(UnmanagedType.Bool)]
    static extern bool PostMessage(IntPtr window, uint message, UIntPtr wParam, IntPtr lParam);
    // The title's lifecycle hook handles WM_SYSCOMMAND/SC_CLOSE.
    public static bool RequestClose(IntPtr window) =>
        window != IntPtr.Zero && PostMessage(window, 0x0112, new UIntPtr(0xF060), IntPtr.Zero);
}
'@
}
$pm = $aux = $game = $null
$oldEnv = @{}
Get-ChildItem Env:LARP_* | ForEach-Object { $oldEnv[$_.Name] = $_.Value }
Write-Host "Sant-VI NG $arm / $Modo. Log e métricas em $run."
Write-Host 'Ctrl+Shift+F7 marca o início do trecho e Ctrl+Shift+F8 o fim. Alt+Enter cobre o monitor.'
try {
    if ($BootMinutos) { [Console]::Beep(880,400) }
    $config.qpc_inicio = [Diagnostics.Stopwatch]::GetTimestamp()
    $config.inicio_utc = [DateTime]::UtcNow.ToString('o')
    $startParams = @{
        FilePath = $exe; WorkingDirectory = $bin; ArgumentList = $launchArgs; NoNewWindow = $true; PassThru = $true
        RedirectStandardOutput = Join-Path $run 'console.txt'
        RedirectStandardError = Join-Path $run 'play.log'
    }
    try {
        Get-ChildItem Env:LARP_* | ForEach-Object { Remove-Item "Env:$($_.Name)" }
        foreach ($key in $runtimeEnv.Keys) { Set-Item "Env:$key" $runtimeEnv[$key] }
        $game = Start-Process @startParams
    } finally {
        Get-ChildItem Env:LARP_* | ForEach-Object { Remove-Item "Env:$($_.Name)" }
        foreach ($key in $oldEnv.Keys) { Set-Item "Env:$key" $oldEnv[$key] }
    }
    $config.pid = $game.Id
    Save-Config
    $aux = Start-NgAux $game.Id $run -GlobalMarks:$legacy
    if ($SemPresentMon) { $config.presentmon = 'desligado por parâmetro' }
    else { $pm = Start-NgPresentMon $game.Id $run }
    $deadline = if ($BootMinutos) { [DateTime]::UtcNow.AddMinutes($BootMinutos) }
    while (-not $game.WaitForExit(500)) {
        if ($deadline -and [DateTime]::UtcNow -ge $deadline) { break }
        if ($pm -and $pm.State -in 'Failed','Completed' -and $config.presentmon -eq 'pendente') {
            $config.presentmon = 'falhou'
            $config.falhas += 'PresentMon falhou ao iniciar.'
            Receive-Job $pm -Keep -ErrorAction Continue *>&1 | Set-Content -LiteralPath (Join-Path $run 'presentmon.log')
            Write-Warning 'PresentMon falhou. Preservando a coleta interna.'
        }
    }
} catch {
    $config.falhas += $_.Exception.Message
    Write-Warning $_.Exception.Message
} finally {
    if ($game -and -not $game.HasExited) {
        $game.Refresh()
        $config.fechamento_janela = [SantVINgWindow]::RequestClose($game.MainWindowHandle)
        if (-not $config.fechamento_janela) { $null = $game.CloseMainWindow() }
        if (-not $game.WaitForExit(25000)) {
            try { $game.Kill(); $null = $game.WaitForExit(5000) }
            catch { $config.falhas += "Falha ao fechar runtime: $_" }
            $config.falhas += 'Fechamento forçado após 25 s.'
        }
    }
    if ($game -and $game.HasExited) {
        $config.codigo_de_saida = $game.ExitCode
        if ($game.ExitCode) { $config.falhas += "Runtime saiu com código $($game.ExitCode)." }
    }
    $config.qpc_fim = [Diagnostics.Stopwatch]::GetTimestamp()
    $config.fim_utc = [DateTime]::UtcNow.ToString('o')
    try { Stop-NgPresentMon $pm ([bool]($game -and $game.HasExited)) }
    catch { $config.falhas += "Limpeza do PresentMon: $_" }
    try { Stop-NgAux $aux } catch { $config.falhas += "Limpeza da coleta auxiliar: $_" }
    if ((Test-Path -LiteralPath (Join-Path $run 'presentmon.csv')) -and $config.presentmon -ne 'falhou') {
        $config.presentmon = 'CSV gravado'
    } elseif (-not $SemPresentMon) {
        $config.presentmon = 'ausente'
        $config.falhas += 'PresentMon não gravou CSV.'
    }
    $required = @('contadores.csv', 'nvidia-smi.csv', 'marcos.csv')
    if (-not $legacy) { $required += 'frames.txt' }
    foreach ($artifact in $required) {
        $file = Get-Item -LiteralPath (Join-Path $run $artifact) -ErrorAction SilentlyContinue
        if (-not $file -or -not $file.Length) {
            $config.falhas += "Artefato de coleta ausente ou vazio: $artifact"
        }
    }
    $stdout = Join-Path $run 'console.txt'
    if (Test-Path -LiteralPath $stdout) {
        Get-Content -LiteralPath $stdout | Add-Content -LiteralPath (Join-Path $run 'play.log')
    }
    try {
        $after = @(Get-NgIntocados)
        $config.intocados = ($before -join '|') -ceq ($after -join '|')
        @('DEPOIS') + $after + @("CONFEREM=$($config.intocados)") | Add-Content -LiteralPath (Join-Path $run 'intocados.txt')
        if (-not $config.intocados) { $config.falhas += 'Hashes de saves ou do perfil NVIDIA divergiram.' }
    } catch { $config.falhas += "Conferência de integridade: $_" }
    $config.cache_bytes_depois = (Get-ChildItem -LiteralPath $cache -Recurse -File | Measure-Object Length -Sum).Sum
    Save-Config
}
& $python -I -X utf8 (Join-Path $PSScriptRoot 'resumir-partida.py') $run
if ($LASTEXITCODE) { throw 'Pós-processamento falhou. Os dados brutos foram preservados.' }
$metrics = Get-Content -LiteralPath (Join-Path $run 'resumo.json') -Raw | ConvertFrom-Json
$config.efetivo = $metrics.efetivo
$config.configuracao_valida = $metrics.configuracao_valida
$config.comparacao_valida = $metrics.comparacao_valida
$config.divergencias = $metrics.divergencias
$config.falhas_de_coleta = $metrics.falhas_de_coleta
Save-Config
if (-not $metrics.comparacao_valida) {
    Write-Host "COMPARAÇÃO INVÁLIDA. Confira resumo.txt em $run" -ForegroundColor Red
    @($metrics.divergencias) + @($metrics.falhas_de_coleta) | ForEach-Object { Write-Host $_ -ForegroundColor Red }
    if (-not ($BootMinutos -and $metrics.configuracao_valida)) { exit 2 }
}
Write-Host "Resultado em $run"
