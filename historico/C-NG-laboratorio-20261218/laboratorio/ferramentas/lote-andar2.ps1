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
    [switch]$Aquecimento,
    [switch]$ExigirManifestoQuente,
    [string]$Tracy = ''
)
$ErrorActionPreference = 'Stop'
# Chamado por -File, as listas chegam como uma string só, separada por vírgulas.
$Bracos = @($Bracos | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
$caps = @($Capturas -split ',' | Where-Object { $_ } | ForEach-Object { [int]$_ })
foreach ($b in $Bracos) { $i = ($b -split '\|')[1]; if (!(Test-Path (Join-Path $i 'game-dir.txt'))) { throw "braço sem instância válida: $b" } }
$falhou = $false
$fer = 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua\ferramentas'
$ini = Join-Path $fer "settings-lote-$(Get-Date -Format yyyyMMdd-HHmmss).ini"
Copy-Item -LiteralPath $SettingsIni -Destination $ini
foreach ($b in $Bracos) {
    $rot, $inst, $exe, $sb, $kv = $b -split '\|', 5
    if (!$exe) { $exe = '' }
    $sb = if ($sb) { [int]$sb } else { 0 }
    $amb = @{}
    if ($kv) { foreach ($par in $kv -split ';') { $k, $v = $par -split '=', 2; if ($k) { $amb[$k] = $v } } }
    if (Test-Path -LiteralPath 'C:\ReC-relatorios\_work\orq\pausa-fila.txt') {
        throw 'fila pausada pelo João antes do próximo braço'
    }
    try {
        $argsRodada = @{
            Rotulo = "$Prefixo-$rot"; Instancia = $inst; Exe = $exe; Roteiro = $Roteiro
            Modelo = $Modelo; Settings = $ini; Segundos = $Segundos
            AndarSegundos = $AndarSegundos; SemCaptura = $true; StreamBudget = $sb
            Capturas = $caps; Serie = $Serie; Tracy = $Tracy; Ambiente = $amb
            Aquecimento = [bool]$Aquecimento; ExigirManifestoQuente = [bool]$ExigirManifestoQuente
        }
        & (Join-Path $fer 'rodar-agua2.ps1') @argsRodada
    } catch {
        $falhou = $true
        Write-Host "braço $rot falhou: $($_.Exception.Message)"
    }
    Start-Sleep -Seconds 8
}

if ($falhou) { throw "Um ou mais braços do lote $Prefixo falharam" }
