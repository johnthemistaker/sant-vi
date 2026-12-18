# Build do larp v1.2.3 com --features diagnostics, a partir do worktree fonte\wt-agua (branch
# local/agua-margem-diag), com target dir próprio. Segura a trava pesada; recusa com pausa ou larp aberto.
param([string]$Rotulo = 'diag', [switch]$SemDiagnostics)
$ErrorActionPreference = 'Stop'
$orq = 'C:\ReC-relatorios\_work\orq'; $trava = Join-Path $orq 'lock-pesado.txt'
if (Test-Path (Join-Path $orq 'pausa-fila.txt')) { throw 'fila pausada' }
if (Test-Path $trava) { throw "trava ocupada: $(Get-Content $trava -Raw)" }
if (Get-Process larp -ErrorAction SilentlyContinue) { throw 'larp aberto' }
$wt = 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua\fonte\wt-agua'
$tgt = "C:\Users\joaop\Projetos\CNF-v1.2.3-agua\build\target-$Rotulo"
$log = "C:\Users\joaop\Projetos\CNF-v1.2.3-agua\build\build-$Rotulo-$(Get-Date -Format yyyyMMdd-HHmmss).log"
New-Item -ItemType Directory -Force (Split-Path $log) | Out-Null
Set-Content -LiteralPath $trava -Value "build $Rotulo pid=$PID desde $(Get-Date -Format o)" -Encoding utf8
try {
    $env:LARP_DXC_JOBS = '4'
    $t0 = Get-Date
    Push-Location $wt
    $feat = if ($SemDiagnostics) { @() } else { @('--features', 'diagnostics') }
    & cargo build --locked --release -p larp @feat --target-dir $tgt -j 10 *>&1 | Tee-Object -FilePath $log | Select-Object -Last 5
    $rc = $LASTEXITCODE
    Pop-Location
    "rc=$rc s=$([math]::Round(((Get-Date)-$t0).TotalSeconds))" | Tee-Object -FilePath $log -Append
    if ($rc -eq 0) { Get-FileHash "$tgt\release\larp.exe" | Format-List | Out-String | Tee-Object -FilePath $log -Append }
} finally {
    if ((Test-Path $trava) -and ((Get-Content $trava -Raw) -match "pid=$PID ")) { Remove-Item -LiteralPath $trava }
}
