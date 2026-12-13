#Requires -Version 7.5
param(
    [ValidateSet('vodka-0.4.15','vodka-0.5.2','clancy-1.7.5')][string]$Braco = 'vodka-0.5.2',
    [ValidateSet('70','atual')][string]$Save = '70',
    [ValidateSet('off','2x')][string]$FG = 'off'
)
$ErrorActionPreference = 'Stop'
$lab = 'C:/Sant-VI-dev/vodka-20261210'
if ($Braco -eq 'vodka-0.4.15') {
    if ($Save -ne '70') { throw 'Referência controlada usa o save de 70%' }
    $evidencia = 'S:/Sant-VI-dev/vodka-20261210/evidencias/otimizacao-profunda'
    $reference = & "$evidencia/baseline-jogo.ps1" -Braco profunda-ref -Modelo70 -SemFG | ConvertFrom-Json
    $reference.environment.LARP_FRAME_GENERATION = $FG
    $reference.environment | Add-Member -NotePropertyMembers @{ LARP_MEM_LOG='1'; LARP_CARD_TIMES='1'; LARP_FRAME_GENERATOR='dlss' } -Force
    $reference | Add-Member -NotePropertyName data_seed -NotePropertyValue 'C:/Users/joaop/Projetos/Sant-VI/laboratorio/Larp-agua/data-modelo-70pct/7952987A'
    $reference | ConvertTo-Json -Depth 8
    return
}
$instancePath = "C:/Sant-VI-dev/comparativo-20261210/$Braco"
$p = Get-Content -LiteralPath "$instancePath/origem.json" -Raw | ConvertFrom-Json
$exe = $p.binary
if ((Get-FileHash -LiteralPath $exe).Hash -ne $p.exe_sha256) { throw 'Hash da instância divergiu' }
$bin = Split-Path -Parent $exe
$prefix = $p.prefix
$envPlan = [ordered]@{}
foreach ($key in ([ordered]@{
    GAME_DIR = Split-Path -Parent $p.title
    DATA_DIR = "$instancePath/data-$Save"
    CACHE_DIR = "$instancePath/cache"
    RESOLUTION = '1920x1080'
    UPSCALER = 'dlss'
    UPSCALER_SCALE = '0.6666666666666666'
    DLSS_PRESET = 'K'
    FRAME_GENERATION = $FG
    FRAME_GENERATOR = 'dlss'
    RR = 'off'
    WAIT_PIPELINES = '1'
    SHADER_REPLACE = "$bin/shader-replace"
    DLSS_PATH = "$bin/dlss"
    STREAMLINE_DIR = "$bin/streamline"
    CARD_TIMES = '1'
    LOG = 'info'
}).GetEnumerator()) {
    $envPlan["${prefix}_$($key.Key)"] = $key.Value
}
$envPlan['TEMP'] = "$instancePath/temp"
$envPlan['TMP'] = "$instancePath/temp"
if ($prefix -eq 'LARP') {
    $envPlan['LARP_TITLE_PRESENT_RAW'] = '1'
    $envPlan['LARP_MEM_LOG'] = '1'
} else {
    $envPlan['CLANCY_LOG'] = 'info,clancy_gpu::hostmem=debug'
    $envPlan['CLANCY_RT_HW_PROBE'] = '1'
}
[ordered]@{
    arm = $Braco
    binary = $exe
    source_commit = $p.runtime_commit
    executable_sha256 = $p.exe_sha256
    seed = $Save
    environment = $envPlan
    args = @('run',$p.title,'--execute','--console','series-x','--stream-budget','2800')
    warmup_args = $(if ($prefix -eq 'LARP') { @('prepare-shaders',(Split-Path -Parent $p.title),'--pipelines') } else { $null })
} | ConvertTo-Json -Depth 8
