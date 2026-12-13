
# Roda um comando pesado (cargo, teste longo, boot de fumaça, análise grande) em fila pela trava comum,
# com CARGO_BUILD_JOBS=6 e o target compartilhado do Sant-VI NG, e grava a saída num log.
# Uso (pwsh 7): fila-pesada.ps1 -Frente <0|A|B|C|D|E|I> -Nome <rótulo> -Dir <pasta de trabalho> -Comando <texto para Invoke-Expression> [-Saida <pasta do log>] [-EsperaMaxMin 240] [-TargetDir <pasta>]
# Rodada Sant-VI NG Candidata 1 (05/12/2026). Derivado do fila-pesada.ps1 da 3.8.
# - Pausa: enquanto existir C:\ReC-relatorios\_work\orq\pausa-fila.txt (pausar-fila.cmd do João), nenhum comando novo começa.
# - Não começa com o jogo aberto (leonida, larp, sant-vi-ng*).
# - Ordem: bilhetes em C:\ReC-relatorios\_work\orq\fila-ng-c1. Frentes 0 (bootstrap) e I (integração) passam na frente;
#   dentro de cada classe, por ordem de chegada. Bilhete de processo morto é descartado.
# - Trava: C:\ReC-relatorios\_work\orq\lock-pesado.txt (owner/pid/start), a mesma da primeira geração.
# - Segure a trava o mínimo possível (alvo: <25 min por comando; boots de fumaça podem passar disso).
# - CARGO_TARGET_DIR compartilhado (padrão C:\Users\joaop\Projetos\Sant-VI\NG\target): as dependências compilam uma vez
#   para todos os worktrees. O executável em <target>\release\larp.exe é sobrescrito pelo próximo build: copie o que
#   precisar DENTRO do mesmo -Comando.
param(
    [Parameter(Mandatory)][string]$Frente,
    [Parameter(Mandatory)][string]$Nome,
    [Parameter(Mandatory)][string]$Dir,
    [Parameter(Mandatory)][string]$Comando,
    [string]$Saida = '',
    [int]$EsperaMaxMin = 240,
    # Duração máxima esperada do comando: ele não começa se puder invadir a janela de uso do João (orq\janela-joao.txt).
    [int]$DuracaoMaxMin = 25,
    [string]$TargetDir = 'C:\Users\joaop\Projetos\Sant-VI\NG\target',
    [string]$Trava = 'C:\ReC-relatorios\_work\orq\lock-pesado.txt',
    [string]$Fila = 'C:\ReC-relatorios\_work\orq\fila-ng-c1'
)
$ErrorActionPreference = 'Stop'
$lock = $Trava
$saida = if ($Saida) { $Saida } else { Join-Path 'C:\ReC-relatorios\_work\sant-vi-ng-c1-20261205' ('logs-' + $Frente) }
New-Item -ItemType Directory -Force -Path $saida | Out-Null
New-Item -ItemType Directory -Force -Path $Fila | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$log = Join-Path $saida ("{0}-{1}.log" -f ($Nome -replace '[^\w.-]', '_'), $stamp)
$env:CARGO_BUILD_JOBS = '6'
if ($TargetDir) { $env:CARGO_TARGET_DIR = $TargetDir }
$limite = (Get-Date).AddMinutes($EsperaMaxMin)

$classe = if ($Frente -eq '0' -or $Frente -like 'I*') { 1 } else { 2 }
$bilhete = Join-Path $Fila ('{0}-{1:D20}-{2}-{3}.pid{4}' -f $classe, [DateTime]::UtcNow.Ticks, ($Frente -replace '[^\w.-]', '_'), ($Nome -replace '[^\w.-]', '_'), $PID)
New-Item -ItemType File -Path $bilhete | Out-Null

function Test-Vez {
    $meu = Split-Path -Leaf $bilhete
    foreach ($t in Get-ChildItem -LiteralPath $Fila -File -ErrorAction SilentlyContinue) {
        if ([string]::CompareOrdinal($t.Name, $meu) -ge 0) { continue }
        $vivo = $false
        if ($t.Name -match '\.pid(\d+)$') {
            $p = Get-Process -Id ([int]$Matches[1]) -ErrorAction SilentlyContinue
            $vivo = [bool]($p -and $p.ProcessName -eq 'pwsh')
        }
        if ($vivo) { return $false }
        Remove-Item -LiteralPath $t.FullName -ErrorAction SilentlyContinue
    }
    return $true
}

function Test-JogoAberto {
    return [bool](Get-Process -Name leonida, larp, 'sant-vi-ng*' -ErrorAction SilentlyContinue)
}

# Janela de uso do João (orq\janela-joao.txt: inicio=/fim= em ISO 8601): nenhum comando começa se puder invadi-la.
function Test-Janela {
    $arq = 'C:\ReC-relatorios\_work\orq\janela-joao.txt'
    if (-not (Test-Path -LiteralPath $arq)) { return $false }
    try {
        $kv = @{}
        foreach ($l in Get-Content -LiteralPath $arq) { if ($l -match '^(\w+)=(.+)$') { $kv[$Matches[1]] = $Matches[2].Trim() } }
        $ini = [DateTimeOffset]::Parse($kv['inicio']); $fim = [DateTimeOffset]::Parse($kv['fim'])
    } catch { return $false }
    $agora = [DateTimeOffset]::Now
    return ($agora.AddMinutes($DuracaoMaxMin) -gt $ini -and $agora -lt $fim)
}

try {
    while ($true) {
        if (Test-JogoAberto) { $limite = $limite.AddSeconds(30); Start-Sleep 30; continue }
        if (Test-Janela) { $limite = $limite.AddSeconds(30); Start-Sleep 30; continue }
        if (Test-Path -LiteralPath 'C:\ReC-relatorios\_work\orq\pausa-fila.txt') { $limite = $limite.AddSeconds(30); Start-Sleep 30; continue }
        if (-not (Test-Vez)) { if ((Get-Date) -gt $limite) { throw 'Fila: tempo de espera esgotado.' }; Start-Sleep 10; continue }
        try {
            $fs = [System.IO.File]::Open($lock, [System.IO.FileMode]::CreateNew, [System.IO.FileAccess]::Write)
            $w = New-Object System.IO.StreamWriter($fs); $w.WriteLine("owner=sant-vi-ng-c1-$Frente-$Nome"); $w.WriteLine("pid=$PID"); $w.WriteLine('start=' + [DateTime]::UtcNow.ToString('o')); $w.Dispose(); break
        } catch [System.IO.IOException] {
            $c = Get-Content -LiteralPath $lock -Raw -ErrorAction SilentlyContinue
            if ($c -match 'pid=(\d+)' -and -not (Get-Process -Id $Matches[1] -ErrorAction SilentlyContinue)) {
                Move-Item -LiteralPath $lock -Destination ($lock -replace 'lock-pesado\.txt$', ('lock-orfao-{0}-{1}.txt' -f (Get-Date -Format 'yyyyMMdd-HHmmss'), $Matches[1]))
                continue
            }
            if ((Get-Date) -gt $limite) { throw "Trava ocupada: $c" }
            Start-Sleep 10
        }
    }
} finally {
    Remove-Item -LiteralPath $bilhete -ErrorAction SilentlyContinue
}
$codigo = 1
try {
    Push-Location $Dir
    try {
        $t0 = Get-Date
        Add-Content -LiteralPath $log -Value ("[fila-cmd] {0} | dir {1} | target {2}`n[fila-cmd] {3}" -f (Get-Date -Format o), $Dir, $env:CARGO_TARGET_DIR, $Comando)
        Invoke-Expression "$Comando *>> `"$log`""
        $codigo = $LASTEXITCODE
        Add-Content -LiteralPath $log -Value ("`n[fila-cmd] código {0} em {1:N0} s" -f $codigo, ((Get-Date) - $t0).TotalSeconds)
    } finally { Pop-Location }
} finally {
    $c = Get-Content -LiteralPath $lock -Raw -ErrorAction SilentlyContinue
    if ($c -match "pid=$PID\b") { Remove-Item -LiteralPath $lock -ErrorAction SilentlyContinue }
}
Write-Host ("{0}: código {1} | log {2}" -f $Nome, $codigo, $log)
exit $codigo
