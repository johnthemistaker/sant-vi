# Gravação dos 4 candidatos a escritor do violeta (frente D-análise) em Quality e Balanced,
# com o build de diagnóstico (tradutor = v1.2.3). Mesma cena (SARC0000), câmera parada, FG off.
param([string[]]$Escalas = @('quality','balanced'))
$ErrorActionPreference = 'Stop'
$base = 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua\Larp-agua'
$hashes = '0d95a0ceb34fc6f1,731a39171b568298,982f3cccd5c04294,577248728544d74b'
foreach ($e in $Escalas) {
    $run = "$base\data-run"
    if (Test-Path $run) { [IO.Directory]::Delete($run, $true) }
    $null = robocopy "$base\data-modelo-sarc0000" $run /E /COPY:DAT /DCOPY:T /R:1 /W:1 /NFL /NDL /NJH /NJS /NP
    & 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua\ferramentas\rodar-agua.ps1' -Rotulo "rec4-$e" -Exe "$base\bin-diag\larp.exe" `
        -Roteiro 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua\roteiros\r3-carregar-parado.txt' -Segundos 200 -Capturas @(150,158,175,190) -Agora @(999) -Gravar @(160,161) `
        -Ambiente @{ LARP_DATA_DIR = $run; LARP_UPSCALER = 'dlss'; LARP_UPSCALER_SCALE = $e; LARP_FRAME_GENERATION = 'off'; LARP_SHARPENING = 'off'; LARP_FIRST_PERSON = 'off';
            LARP_RECORD = $hashes; LARP_RECORD_FIRST = '2'; LARP_RECORD_CROP = '0.25,0.30,0.55,0.40'; LARP_RECORD_TOGGLE_GB = '4' }
    Start-Sleep -Seconds 5
}
