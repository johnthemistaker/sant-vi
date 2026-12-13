#Requires -Version 7.5
[CmdletBinding()]
param(
    [ValidateSet('A-original','B-sonda','C-pso')][string]$Braco = 'B-sonda',
    [ValidateSet('diagnostico','desempenho','uso')][string]$Perfil = 'diagnostico',
    [switch]$SemRetencao,
    [switch]$Jogar
)
$ErrorActionPreference = 'Stop'
$lab = 'C:\Sant-VI-dev\vodka-20261210'
$vereda = 'C:\Users\joaop\Projetos\Lancador'
. (Join-Path $vereda 'procedimento.ps1')

$instance = Join-Path $lab "instancias/$Braco"
$provenance = Get-Content -LiteralPath (Join-Path $instance 'origem.json') -Raw | ConvertFrom-Json
$bin = Join-Path $instance 'bin'
$exe = Join-Path $bin 'vodka.exe'
$data = Join-Path $instance 'data'
$runtimeCache = Join-Path $lab 'instancias/B-sonda/cache'
$saveCopy = Join-Path $data '7952987A/saves'
$runtimeTemp = Join-Path $instance 'temp'
foreach ($path in $exe,$data,$runtimeCache,$saveCopy,$runtimeTemp) { Confirmar-Caminho $path }
if ((Hash-Arquivo $exe) -cne $provenance.exe_sha256) { throw 'O EXE diverge da revisão preparada.' }
if ((Hash-Arquivo $provenance.title) -cne $provenance.title_sha256) { throw 'O título mudou desde a preparação.' }
if (!(Get-ChildItem -LiteralPath $saveCopy -Filter manifest -File -Recurse | Select-Object -First 1)) {
    throw 'Instância privada sem save válido.'
}

$runtimeEnv = [ordered]@{
    LARP_GAME_DIR = (Split-Path -Parent $provenance.title)
    LARP_DATA_DIR = $data
    LARP_CACHE_DIR = $runtimeCache
    LARP_RESOLUTION = '1920x1080'
    LARP_UPSCALER = 'dlss'
    LARP_UPSCALER_SCALE = '0.6666666666666666'
    LARP_DLSS_PRESET = 'M'
    LARP_FRAME_GENERATION = 'off'
    LARP_RR = 'off'
    LARP_WAIT_PIPELINES = '1'
    LARP_SHADER_REPLACE = (Join-Path $bin 'shader-replace')
    LARP_DLSS_PATH = (Join-Path $bin 'dlss')
    LARP_FSR_PATH = (Join-Path $bin 'fsr')
    LARP_STREAMLINE_DIR = (Join-Path $bin 'streamline')
    LARP_LOG = 'info'
    TEMP = $runtimeTemp
    TMP = $runtimeTemp
}
if ($Perfil -ceq 'diagnostico') {
    $runtimeEnv['LARP_MEM_LOG'] = '1'
    $runtimeEnv['LARP_CARD_TIMES'] = '1'
    if ($Braco -ceq 'B-sonda') { $runtimeEnv['LARP_TEXHEAP_DETAIL'] = '1' }
}
if ($Perfil -ceq 'uso') {
    $runtimeEnv['LARP_DLSS_PRESET'] = 'K'
    $runtimeEnv['LARP_FRAME_GENERATION'] = '2x'
    $runtimeEnv.Remove('LARP_WAIT_PIPELINES')
}
if ($Braco -ceq 'C-pso' -and !$SemRetencao) {
    $runtimeEnv['LARP_PSO_RETAIN_SLOW'] = '1'
}
$arguments = @('run', $provenance.title, '--execute', '--console', 'series-x', '--stream-budget', '2800')
$metadata = [ordered]@{
    capture_root = (Join-Path $lab 'capturas')
    arm = $Braco
    profile = $Perfil
    started = (Get-Date).ToString('o')
    binary = $exe
    executable_sha256 = $provenance.exe_sha256
    title_sha256 = $provenance.title_sha256
    args = $arguments
    environment = $runtimeEnv
}
if (!$Jogar) { $metadata | ConvertTo-Json -Depth 5; return }

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
if ($principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Execute como usuário normal. A Vodka pode gravar o perfil NVIDIA quando elevada.'
}
if (Test-Path -LiteralPath $pausa) { throw 'A fila está pausada.' }
if (Test-Path -LiteralPath $alerta) { throw 'A vigia do diretório do título bloqueou a partida.' }
$owner = "owner=vodka-diagnostico-$Braco pid=$PID"
Entrar-Trava $owner $false
try {
    Confirmar-PCDisponivel
    if (Test-Path -LiteralPath $pausa) { throw 'A fila está pausada.' }
    $run = Join-Path $lab ("capturas/{0}-{1}-{2}" -f (Get-Date -Format 'yyyyMMdd-HHmmss-fff'), $Braco, $Perfil)
    New-Item -ItemType Directory -Path $run | Out-Null
    $metadata | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $run 'config.json') -Encoding utf8
    $start = [Diagnostics.ProcessStartInfo]::new($exe)
    $start.WorkingDirectory = $instance
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    foreach ($key in @($start.Environment.Keys)) {
        if ($key -match '^(LARP_|VKD3D_|CLANCY_|DARNER_)') { [void]$start.Environment.Remove($key) }
    }
    foreach ($entry in $runtimeEnv.GetEnumerator()) { $start.Environment[$entry.Key] = $entry.Value }
    foreach ($arg in $arguments) { $start.ArgumentList.Add($arg) }
    $stdout = [IO.File]::Create((Join-Path $run 'play.log'))
    try {
        $stderr = [IO.File]::Create((Join-Path $run 'play.err'))
        try {
            $process = [Diagnostics.Process]::Start($start)
            try {
                $copies = @($process.StandardOutput.BaseStream.CopyToAsync($stdout),
                            $process.StandardError.BaseStream.CopyToAsync($stderr))
                Write-Host "Vodka $Braco em execução. Logs em $run"
                $process.WaitForExit()
                [Threading.Tasks.Task]::WaitAll([Threading.Tasks.Task[]]$copies)
                if ($process.ExitCode -ne 0) { throw "Vodka encerrou com código $($process.ExitCode). Logs em $run" }
            } finally {
                $process.WaitForExit()
                $process.Dispose()
            }
        } finally { $stderr.Dispose() }
    } finally { $stdout.Dispose() }
} finally { Remover-MarcadorProprio $trava $owner }

