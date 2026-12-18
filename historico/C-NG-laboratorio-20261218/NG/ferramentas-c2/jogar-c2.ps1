[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Pacote,
    [Parameter(Mandatory)][string]$Titulo,
    [Parameter(Mandatory)][string]$DadosC2,
    [ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9_-]*$')][string]$CacheIdentidade = 'padrao',
    [string]$SaveSeedC2,
    [string]$Gpu,
    [ValidateSet('bin','bin-diag')][string]$Bin = 'bin',
    [switch]$ElevarPresentMon
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'coleta.ps1')
Assert-C2StandardUser
$protocol = 'C:\ReC-relatorios\_work\orq'
if (!(Test-Path (Join-Path $protocol 'pausa-fila.txt')) -or (Test-Path (Join-Path $protocol 'lock-pesado.txt'))) {
    throw 'A partida manual exige a fila pausada e sem operação com a trava.'
}
if (Get-Process larp,leonida,leonida_sm,victory,darner -ErrorAction SilentlyContinue) {
    throw 'Há outro runtime em execução.'
}
if ((Get-PSDrive C).Free -lt 15GB) { throw 'C: precisa de pelo menos 15 GiB livres.' }

$package = (Resolve-Path -LiteralPath $Pacote).Path
$binDir = Join-Path $package $Bin
$exe = (Get-Item -LiteralPath (Join-Path $binDir 'larp.exe')).FullName
$titlePath = (Get-Item -LiteralPath $Titulo).FullName
$build = Get-Content -LiteralPath (Join-Path $package 'BUILD.txt') -Raw
if ($build -notmatch '(?im)^commit\s*:\s*([0-9a-f]{7,40})\b') { throw 'BUILD.txt precisa informar o commit do pacote.' }
$commit = $Matches[1]
$python = (Get-Command python.exe -CommandType Application | Select-Object -First 1).Source
$audioCount = & $python -I -X utf8 (Join-Path $PSScriptRoot 'wasapi.py')
if ($LASTEXITCODE -or $audioCount -notmatch '^\d+$' -or [int]$audioCount -lt 1) {
    throw 'O WASAPI não confirmou uma saída ativa. Conecte o fone e verifique a saída de áudio do Windows.'
}

$presentMon = Join-Path $PSScriptRoot 'presentmon/PresentMon-2.6.1-x64.exe'
if ((Get-FileHash -LiteralPath $presentMon).Hash -ne '809c339627136cb618b1c702a330045614d90bed42a9a4c74f0d817d8142845a') {
    throw 'PresentMon 2.6.1 ausente ou divergente.'
}

$root = [IO.Path]::GetFullPath($DadosC2)
if ((Split-Path $root -Leaf) -notmatch '^c2(?:-[\w-]+)?$') { throw 'DadosC2 precisa apontar para um namespace c2 ou c2-<nome>.' }
$seed = if ($SaveSeedC2) {
    $seedPath = (Resolve-Path -LiteralPath $SaveSeedC2).Path
    $prefix = $root.TrimEnd('\', '/') + [IO.Path]::DirectorySeparatorChar
    if (!(Test-Path -LiteralPath $seedPath -PathType Container) -or
        !$seedPath.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'A origem do seed deve ser uma pasta dentro de DadosC2.'
    }
    $seedPath
}
$id = 'c2-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '-' + [guid]::NewGuid().ToString('N').Substring(0, 6)
$run = (New-Item -ItemType Directory -Path (Join-Path $root "medicoes/$id")).FullName
$runData = (New-Item -ItemType Directory -Path (Join-Path $root "partidas/$id")).FullName
$cache = (New-Item -ItemType Directory -Force -Path (Join-Path $root "cache/$CacheIdentidade")).FullName
if ($seed) { Copy-Item -LiteralPath $seed -Destination (Join-Path $runData 'data') -Recurse }
else { $null = New-Item -ItemType Directory -Path (Join-Path $runData 'data') }

$runtimeEnv = [ordered]@{
    LARP_RESOLUTION = '1920x1080'; LARP_UPSCALER = 'dlss'; LARP_UPSCALER_SCALE = 'quality'
    LARP_FRAME_GENERATION = 'off'; LARP_REFLEX = 'off'; LARP_TEXTURE_DETAIL = 'full'; LARP_FRAME_RATE = '60'
    LARP_DSTORAGE_CACHE_GB = '4'; LARP_DLSS_PATH = Join-Path $binDir 'dlss'; LARP_FSR_PATH = Join-Path $binDir 'fsr'
    LARP_SHADER_REPLACE = Join-Path $binDir 'shader-replace'; LARP_LOG = 'info'
    LARP_MEASUREMENT_MARKERS = 'confirmado'
}
Get-ChildItem Env:LARP_* | ForEach-Object { $runtimeEnv[$_.Name] = $_.Value }
$runtimeEnv.LARP_DATA_DIR = Join-Path $runData 'data'
$runtimeEnv.LARP_CACHE_DIR = $cache
$runtimeEnv.LARP_MEASUREMENT_DIR = $run
$launchArgs = @('run', $titlePath, '--execute', '--console', 'series-s', '--', '-skipToIIS')
$session = 'SantVI_C2_' + [guid]::NewGuid().ToString('N')
$config = [ordered]@{
    exe = $exe; commit = $commit; executavel_sha256 = (Get-FileHash -LiteralPath $exe).Hash
    pacote = $package; build = $build; argumentos = $launchArgs; ambiente = $runtimeEnv
    wasapi_saidas_ativas = [int]$audioCount; cpu_logicos = [Environment]::ProcessorCount
    seed = $seed; dados = $runtimeEnv.LARP_DATA_DIR; cache = $cache; qpc_frequencia = [Diagnostics.Stopwatch]::Frequency
    gpu_selector = $Gpu; presentmon = '2.6.1'; presentmon_sessao = $session; presentmon_elevado = [bool]$ElevarPresentMon
    pedido = [ordered]@{ render = '1280x720'; output = '1920x1080'; upscaler = 'dlss'; mode = 'quality'; fg = 0; reflex = 'off'; rt = 'hardware' }
    falhas = @()
}
function Save-C2Config { $config | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $run 'config.json') }

$game = $pm = $nvml = $pdh = $null
Write-Host "Medição $id em $run. Ctrl+Shift+F7 inicia e Ctrl+Shift+F8 encerra o trecho."
try {
    $clock = Get-C2Clock
    $config.qpc_inicio = $clock.qpc
    $config.inicio_utc = $clock.utc
    $game = Start-C2Process $exe $launchArgs $run 'runtime' $binDir ([hashtable]$runtimeEnv)
    $config.pid = $game.Id
    $config.processo_inicio_utc = $game.StartTime.ToUniversalTime().ToString('o')
    Save-C2Config
    $nvml = Start-C2Nvml $python $game $run $Gpu
    $pdh = Start-C2Pdh $game $run
    $pm = Start-C2PresentMon $game $run $session -Elevate:$ElevarPresentMon
    Wait-C2Capture $game $pm $session
    $ready = Get-C2Clock
    $config.presentmon_confirmado_qpc = $ready.qpc
    $config.presentmon_confirmado_utc = $ready.utc
    Save-C2Config
} catch {
    $config.falhas += $_.Exception.Message
    Write-Warning $_.Exception.Message
} finally {
    if ($game) {
        if (!$game.HasExited) {
            Write-Host 'A medição termina quando o runtime fechar pela janela.'
            $game.WaitForExit()
        }
        $game.Refresh()
        $config.codigo_de_saida = $game.ExitCode
        $config.fim_utc = $game.ExitTime.ToUniversalTime().ToString('o')
        $config.duracao_processo_s = ($game.ExitTime - $game.StartTime).TotalSeconds
        if ($game.ExitCode) { $config.falhas += "Runtime saiu com código $($game.ExitCode)." }
        try { Complete-C2PresentMon $game $pm $run $session -Elevate:$ElevarPresentMon }
        catch { $config.falhas += $_.Exception.Message }
        $game.Dispose()
    }
    foreach ($pair in @(@($nvml, 'NVML'), @($pdh, 'PDH'), @($pm, 'PresentMon'))) {
        if ($pair[0]) {
            try { Complete-C2Collector $pair[0] $pair[1] }
            catch { $config.falhas += $_.Exception.Message }
            $pair[0].Dispose()
        } else { $config.falhas += "$($pair[1]) não iniciou." }
    }
    Save-C2Config
}
& $python -I -X utf8 (Join-Path $PSScriptRoot 'resumir-c2.py') $run
exit $LASTEXITCODE
