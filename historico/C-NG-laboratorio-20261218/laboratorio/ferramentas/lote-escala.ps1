# Lote A/B na mesma cena: save SARC0000 (casa de palafita, de dia, de frente para as ilhotas),
# câmera parada, FG off. Cada braço parte de uma cópia nova do modelo de dados (o jogo grava
# autosave ao carregar; sem isso o braço seguinte carregaria outro estado).
# Braço: '<escala>:<rótulo>[:CHAVE=valor;CHAVE=valor]'.
param([string[]]$Bracos = @('balanced:b058','0.652:e0652','0.77:uq077','quality:q-rep'), [int[]]$Capturas = @(150,160,170,180,190), [int]$Segundos = 196, [string]$Exe = '', [int[]]$Agora = $null, [string]$Prefixo = 'esc', [string]$Roteiro = 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua\roteiros\r3-carregar-parado.txt')
$ErrorActionPreference = 'Stop'
$base = 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua\Larp-agua'
$modelo = "$base\data-modelo-sarc0000"
$sv = '7952987A\saves\0009000000000001\00000000-0000-0000-0000-00007952987a'
if (-not (Test-Path $modelo)) {
    $null = robocopy "$base\data" $modelo /E /COPY:DAT /DCOPY:T /R:1 /W:1 /NFL /NDL /NJH /NJS /NP
    Get-ChildItem "$modelo\$sv" -Directory | Where-Object { $_.Name -like 'SARC*' -and $_.Name -notlike 'SARC0000~*' } | ForEach-Object { [IO.Directory]::Delete($_.FullName, $true) }
}
foreach ($b in $Bracos) {
    $escala, $rot, $extra = $b -split ':', 3
    $run = "$base\data-run"
    if (Test-Path $run) { [IO.Directory]::Delete($run, $true) }
    $amb = @{ LARP_UPSCALER = 'dlss'; LARP_UPSCALER_SCALE = $escala; LARP_FRAME_GENERATION = 'off'; LARP_SHARPENING = 'off'; LARP_FIRST_PERSON = 'off' }
    $origem = $modelo
    if ($extra) { foreach ($kv in $extra -split ';') { $k, $v = $kv -split '=', 2; if ($k -eq 'MODELO') { $origem = $v } else { $amb[$k] = $v } } }
    $null = robocopy $origem $run /E /COPY:DAT /DCOPY:T /R:1 /W:1 /NFL /NDL /NJH /NJS /NP
    $amb['LARP_DATA_DIR'] = $run
    try {
        & 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua\ferramentas\rodar-agua.ps1' -Rotulo "$Prefixo-$rot" -Exe $Exe -Agora $Agora -Roteiro $Roteiro -Segundos $Segundos -Capturas $Capturas -Ambiente $amb
    } catch { Write-Host "braço $rot falhou: $($_.Exception.Message)" }
    Start-Sleep -Seconds 5
}
