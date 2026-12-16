$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$copy = Join-Path ([IO.Path]::GetTempPath()) ("sant-next-video-test-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $copy | Out-Null
try {
    Copy-Item (Join-Path $root 'video-next.ps1') $copy
    . (Join-Path $copy 'video-next.ps1')
    $ini = "[picture]`nupscaler=dlss`nupscaler_mode=quality`nframe_generator=dlss`nframe_generation=4x`nray_reconstruction=on`nreflex=boost`nframe_warp=on`nresolution=1920x1080`nframe_rate=40`nperformance_hud=compact`n"
    $plan = Ler-OpcoesVideoNext $ini
    if ($plan.LARP_FRAME_GENERATION -ne '4x' -or $plan.LARP_RR -ne 'on' -or $plan.LARP_UPSCALER_SCALE -ne '0.6666666666666666') { throw 'Plano derivado incorreto' }
    $base = @{ LARP_DLSS_PATH='dlss'; LARP_STREAMLINE_DIR='streamline'; LARP_XESS_PATH='xess' }
    $launch = Montar-AmbienteVideoNext $base
    foreach ($key in @('LARP_UPSCALER','LARP_UPSCALER_SCALE','LARP_FRAME_GENERATOR','LARP_FRAME_GENERATION','LARP_RR','LARP_REFLEX','LARP_FRAME_WARP','LARP_RESOLUTION','LARP_FRAME_RATE')) {
        if ($launch.ContainsKey($key)) { throw "Override inesperado: $key" }
    }
    foreach ($key in $base.Keys) { if ($launch[$key] -ne $base[$key]) { throw "Caminho perdido: $key" } }
    if ($launch.LARP_NEXT_INI -ne '1') { throw 'LARP_NEXT_INI ausente' }
    $explicit = Montar-AmbienteVideoNext $base 2 $true
    if ($explicit.LARP_UPSCALER -ne 'xess' -or $explicit.LARP_FRAME_GENERATION -ne '2x' -or $explicit.LARP_XESS_FG -ne '2') { throw 'Parâmetros explícitos perdidos' }
    $intel = Ler-OpcoesVideoNext "[picture]`nupscaler=xess`nframe_generator=xess`nframe_generation=2x`nreflex=off`n"
    if ($intel.LARP_XESS_FG -ne '2') { throw 'XeFG 2x incorreto' }
    $rejected = $false
    try { $null = Ler-OpcoesVideoNext "[picture]`nupscaler=xess`nray_reconstruction=on`n" } catch { $rejected = $true }
    if (!$rejected) { throw 'RR deve exigir DLSS' }
    'Video Next: OK'
} finally { Remove-Item -LiteralPath $copy -Recurse -Force }
