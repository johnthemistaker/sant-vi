[CmdletBinding()]
param(
    [switch]$SemElevacao,
    [string]$Binario,
    [string]$Saida = (Join-Path 'C:\Users\joaop\Projetos\Sant-VI\NG\medicoes' ('teste-coletor-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff')))
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'coleta-ng.ps1')
if (-not $Binario) {
    $targetDir = if ($env:CARGO_TARGET_DIR) { $env:CARGO_TARGET_DIR } else { 'C:\Users\joaop\Projetos\Sant-VI\NG\frentes\A\target' }
    $Binario = Join-Path $targetDir 'ng-present-test\present-smoke.exe'
}
$target = $null
$pm = $null
$verdict = 'REPROVADO'
$detail = ''
try {
    Assert-NgStandardUser
    $binPath = (Resolve-Path -LiteralPath $Binario).Path
    $run = (New-Item -ItemType Directory -Force -Path $Saida).FullName
    $signal = Join-Path $run 'present.start'
    $target = Start-Process -FilePath $binPath -ArgumentList ('"{0}"' -f $signal) -PassThru
    $pm = Start-NgPresentMon $target.Id $run -SemElevacao:$SemElevacao
    $start = Wait-NgPresentMonStart $pm $(if ($SemElevacao) { 15 } else { 120 })
    if (-not $start) {
        if (-not $SemElevacao) { $verdict = 'PENDENTE' }
        throw 'PresentMon não confirmou a abertura no prazo de elevação.'
    }
    $sessionReady = $false
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        if (Test-NgSession) { $sessionReady = $true; break }
        $end = Get-NgPresentMonEvents $pm | Where-Object etapa -eq 'fim' | Select-Object -First 1
        if ($end) { throw "PresentMon saiu com código $($end.codigo) antes de abrir ETW." }
        Start-Sleep -Milliseconds 250
    }
    if (-not $sessionReady) { throw "PresentMon PID $($start.pid) não abriu a sessão ETW dedicada." }
    $null = New-Item -ItemType File -Path $signal
    if (-not $target.WaitForExit(30000) -or $target.ExitCode -ne 0) { throw "Falha no processo gráfico. Código $($target.ExitCode)." }
    $targetId = $target.Id
    Stop-NgPresentMon $pm $true
    $pm = $null
    $rows = @(Import-Csv -LiteralPath (Join-Path $run 'presentmon.csv'))
    $chains = @($rows | Group-Object SwapChainAddress)
    if ($rows.Count -lt 20 -or @($rows | Where-Object ProcessID -ne $targetId).Count -or
        $chains.Count -ne 1 -or $chains[0].Name -notmatch '^0x[0-9a-f]+$' -or $chains[0].Name -match '^0x0+$' -or
        $rows[0].Application -ne 'present-smoke.exe') {
        throw "CSV inválido para PID $targetId. Linhas=$($rows.Count), swapchains=$($chains.Name -join ',')."
    }
    $valid = @($rows | Where-Object {
        $ticks = $_.CPUStartQPC
        if (-not $ticks) { $ticks = $_.CPUStartTime }
        if (-not $ticks) { $ticks = $_.QPCTime }
        $ms = 0.0
        $ticks -match '^\d+$' -and [double]::TryParse($_.FrameTime, [Globalization.NumberStyles]::Float,
            [Globalization.CultureInfo]::InvariantCulture, [ref]$ms) -and $ms -gt 0
    })
    if ($valid.Count -lt 20 -or (Test-NgSession)) {
        throw "Captura sem 20 intervalos válidos com QPC ou sessão ETW remanescente."
    }
    $verdict = 'APROVADO'
    $detail = "$($valid.Count) linhas válidas para PID $targetId swapchain $($chains[0].Name). Sessão ETW ausente."
} catch {
    $detail = $_.Exception.Message
} finally {
    if ($target -and -not $target.HasExited) {
        $null = $target.CloseMainWindow()
        if (-not $target.WaitForExit(1000)) { $target.Kill(); $null = $target.WaitForExit(3000) }
    }
    if ($pm) {
        try { Stop-NgPresentMon $pm ([bool]($target -and $target.HasExited)) }
        catch { $verdict = 'REPROVADO'; $detail += " Limpeza: $($_.Exception.Message)" }
    }
    if ($target) { $target.Dispose() }
}
$report = "$verdict - $detail"
if ($run) { $report | Set-Content -LiteralPath (Join-Path $run 'resultado.txt') }
Write-Host $report
if ($verdict -eq 'APROVADO') { exit 0 }
if ($verdict -eq 'PENDENTE') { exit 2 }
exit 1
