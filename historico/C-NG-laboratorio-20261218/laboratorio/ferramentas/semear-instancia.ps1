# Semeia a instância isolada Larp-agua com cópias conferidas:
# - cache: cópia integral do cache da CNF v1.2.2 (a v1.2.3 mantém cache e pipelines), conferida
#   arquivo por arquivo (bytes e SHA-256) e com os blobs de pipeline checados pelo hash do larp;
# - data: cópia dos saves e do settings.ini da v1.2.2 (estado do João após a sessão das 04:56–08:07).
# A origem só é lida. Exige fila livre, sem larp aberto, e segura a trava pesada.
$ErrorActionPreference = 'Stop'
$orq = 'C:\ReC-relatorios\_work\orq'
$trava = Join-Path $orq 'lock-pesado.txt'
$raiz = 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua'
$ori = 'C:\Users\joaop\Projetos\CNF-v1.2.2\Larp-teste'
$dst = Join-Path $raiz 'Larp-agua'
$ev = Join-Path $raiz 'evidencias'
New-Item -ItemType Directory -Force $ev | Out-Null
if (Test-Path (Join-Path $orq 'pausa-fila.txt')) { throw 'fila pausada' }
if (Test-Path $trava) { throw "trava ocupada: $(Get-Content $trava -Raw)" }
if (Get-Process larp -ErrorAction SilentlyContinue) { throw 'larp aberto' }
foreach ($d in 'cache', 'data') { if (Test-Path (Join-Path $dst $d)) { throw "$d já existe no destino" } }
Set-Content -LiteralPath $trava -Value "semear-instancia agua pid=$PID desde $(Get-Date -Format o)" -Encoding utf8
$py = (Get-Command python).Source
$estado = [ordered]@{ inicio = (Get-Date -Format o); origem = $ori; destino = $dst }
try {
    foreach ($d in 'cache', 'data') {
        $t0 = Get-Date
        $null = robocopy (Join-Path $ori $d) (Join-Path $dst $d) /E /COPY:DAT /DCOPY:T /R:1 /W:1 /MT:8 /NFL /NDL /NJH /NJS /NP
        $rc = $LASTEXITCODE
        if ($rc -ge 8) { throw "robocopy $d terminou com código $rc" }
        & $py -I 'C:\Users\joaop\Projetos\CNF-v1.2.2\ferramentas\conferir-copia-cache.py' (Join-Path $ori $d) (Join-Path $dst $d) (Join-Path $ev "semeadura-$d-inventario.csv") (Join-Path $ev "semeadura-$d-conferencia.json")
        if ($LASTEXITCODE -ne 0) { throw "conferência de $d falhou ($LASTEXITCODE)" }
        $estado["${d}_robocopy"] = $rc
        $estado["${d}_s"] = [math]::Round(((Get-Date) - $t0).TotalSeconds, 1)
    }
    $blobs = Get-ChildItem (Join-Path $dst 'cache\pipelines') -Directory -Filter 'blobs-*' | Select-Object -First 1
    & 'C:\Users\joaop\Projetos\CNF-v1.2.2\ferramentas\conferir-blobs\conferir-blobs.exe' $blobs.FullName (Join-Path $ev 'semeadura-blobs.tsv') (Join-Path $ev 'semeadura-blobs.json')
    $estado.blobs_codigo = $LASTEXITCODE
    $estado.blobs = Get-Content (Join-Path $ev 'semeadura-blobs.json') -Raw | ConvertFrom-Json
    $estado.ok = $true
} catch {
    $estado.erro = $_.Exception.Message
    $estado.ok = $false
    throw
} finally {
    $estado.fim = (Get-Date -Format o)
    $estado | ConvertTo-Json -Depth 5 | Set-Content (Join-Path $ev 'semeadura-instancia.json') -Encoding utf8
    if ((Test-Path $trava) -and ((Get-Content $trava -Raw) -match "pid=$PID ")) { Remove-Item -LiteralPath $trava }
}
