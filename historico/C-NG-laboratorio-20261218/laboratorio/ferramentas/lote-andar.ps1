# Lote com o João andando (segura W entre os 3 bipes curtos e os 2 bipes longos), na cena da cidade (save "70%").
# Cada braço parte de uma cópia nova do modelo de dados (o jogo grava autosave ao carregar), com o settings.ini
# atual do João (cópia tirada no início do lote), sem variáveis de imagem: quem manda é o settings.ini.
# Braço: '<rótulo>|<pasta da instância>[|<larp.exe>[|<stream budget MB>[|K=V;K=V]]]'. A instância precisa ter cache próprio aquecido.
# -AndarSegundos 0 = parado (sem bipes); -Capturas = prints da janela nos segundos dados.
param(
    [Parameter(Mandatory)] [string[]]$Bracos,
    [string]$Modelo = 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua\Larp-agua\data-modelo-70pct',
    [string]$SettingsIni = 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua\ferramentas\base\settings.ini',
    [int]$AndarSegundos = 60,
    [int]$Segundos = 360,
    [string]$Prefixo = 'andar',
    [string]$Roteiro = 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua\roteiros\r3-carregar-parado.txt',
    [string]$Capturas = '',
    [string]$Serie = '',
    [string]$Tracy = ''
)
$ErrorActionPreference = 'Stop'
# Chamado por -File, as listas chegam como uma string só, separada por vírgulas.
$Bracos = @($Bracos | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
$caps = @($Capturas -split ',' | Where-Object { $_ } | ForEach-Object { [int]$_ })
foreach ($b in $Bracos) {
    $rotulo, $instancia, $binario = $b -split '\|', 5
    if (!$instancia -or !(Test-Path -LiteralPath (Join-Path $instancia 'game-dir.txt') -PathType Leaf)) {
        throw "Braço sem instância válida: $b"
    }
    if (!$binario) { $binario = Join-Path $instancia 'bin\larp.exe' }
    if (!(Test-Path -LiteralPath $binario -PathType Leaf)) {
        throw "Runtime ausente no braço $rotulo ($binario). Informe o executável no terceiro campo."
    }
}
$fer = 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua\ferramentas'
$ini = Join-Path $fer "settings-lote-$(Get-Date -Format yyyyMMdd-HHmmss).ini"
Copy-Item -LiteralPath $SettingsIni -Destination $ini
foreach ($b in $Bracos) {
    $rot, $inst, $exe, $sb, $kv = $b -split '\|', 5
    if (!$exe) { $exe = '' }
    $sb = if ($sb) { [int]$sb } else { 0 }
    $amb = @{}
    if ($kv) { foreach ($par in $kv -split ';') { $k, $v = $par -split '=', 2; if ($k) { $amb[$k] = $v } } }
    $run = Join-Path $inst 'data-run'
    if (Test-Path $run) { [IO.Directory]::Delete($run, $true) }
    $null = robocopy $Modelo $run /E /COPY:DAT /DCOPY:T /R:1 /W:1 /NFL /NDL /NJH /NJS /NP
    if ($LASTEXITCODE -ge 8) { throw "robocopy do modelo: $LASTEXITCODE" }
    Copy-Item -LiteralPath $ini -Destination (Join-Path $run '7952987A\settings.ini') -Force
    try {
        & (Join-Path $fer 'rodar-agua.ps1') -Rotulo "$Prefixo-$rot" -Instancia $inst -Exe $exe -Roteiro $Roteiro `
            -Segundos $Segundos -AndarSegundos $AndarSegundos -SemCaptura -StreamBudget $sb -Capturas $caps -Serie $Serie -Tracy $Tracy `
            -Ambiente ($amb + @{ LARP_DATA_DIR = $run })
    } catch { Write-Host "braço $rot falhou: $($_.Exception.Message)" }
    Start-Sleep -Seconds 8
}
