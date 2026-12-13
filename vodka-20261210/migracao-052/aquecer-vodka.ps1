#Requires -Version 7.5
param([switch]$Executar)
$ErrorActionPreference = 'Stop'
$plan = & "$PSScriptRoot/plano-ab.ps1" -Braco vodka-0.5.2 | ConvertFrom-Json
if (!$Executar) { $plan | ConvertTo-Json -Depth 8; return }
if ((Get-Content -LiteralPath 'C:/ReC-relatorios/_work/orq/lock-pesado.txt' -Raw) -notmatch "(?m)^pid=$PID\s*$") {
    throw 'Execute pela fila pesada'
}
. 'C:/Users/joaop/Projetos/Lancador/procedimento.ps1'
Confirmar-PCDisponivel
if (Test-Path -LiteralPath $pausa) { throw 'Fila pausada' }
$s = [Diagnostics.ProcessStartInfo]::new($plan.binary)
$s.UseShellExecute = $false
$s.WorkingDirectory = Split-Path -Parent $plan.binary
foreach ($key in @($s.Environment.Keys)) {
    if ($key -match '^(LARP_|CLANCY_|VKD3D_|DARNER_)') { [void]$s.Environment.Remove($key) }
}
foreach ($item in $plan.environment.PSObject.Properties) { $s.Environment[$item.Name] = [string]$item.Value }
foreach ($arg in $plan.warmup_args) { $s.ArgumentList.Add($arg) }
$proc = [Diagnostics.Process]::Start($s)
try {
    $proc.WaitForExit()
    exit $proc.ExitCode
} finally {
    $proc.Dispose()
}
