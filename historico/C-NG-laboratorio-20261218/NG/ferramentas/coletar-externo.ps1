[CmdletBinding()]
param([Parameter(Mandatory)][int]$ProcessId, [Parameter(Mandatory)][string]$Saida, [switch]$SemPresentMon)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'coleta-ng.ps1')
Assert-NgStandardUser
$target = Get-Process -Id $ProcessId
if ($target.ProcessName -notin 'larp','leonida','leonida_sm','victory','darner') { throw "PID $ProcessId não é um runtime legado conhecido." }
$run = (New-Item -ItemType Directory -Path $Saida).FullName
@{
    pid = $ProcessId; executavel = $target.ProcessName
    qpc_frequencia = [Diagnostics.Stopwatch]::Frequency
    qpc_inicio_coleta = [Diagnostics.Stopwatch]::GetTimestamp()
    inicio_utc = [DateTime]::UtcNow.ToString('o')
} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $run 'config.json')
$pm = $null
$aux = $null
try {
    $aux = Start-NgAux $ProcessId $run -GlobalMarks
    if (-not $SemPresentMon) { $pm = Start-NgPresentMon $ProcessId $run }
    Write-Host "Coletando PID $ProcessId em $run. Ctrl+Shift+F7/F8 com a janela em foco."
    $pmFailureReported = $false
    while (-not $target.WaitForExit(500)) {
        if ($pm -and $pm.State -in 'Failed','Completed' -and -not $pmFailureReported) {
            Receive-Job $pm -ErrorAction Continue
            Write-Warning 'PresentMon falhou. PDH, NVML e marcos continuam.'
            $pmFailureReported = $true
        }
    }
} finally {
    try { Stop-NgPresentMon $pm $target.HasExited } finally { Stop-NgAux $aux; $target.Dispose() }
}
