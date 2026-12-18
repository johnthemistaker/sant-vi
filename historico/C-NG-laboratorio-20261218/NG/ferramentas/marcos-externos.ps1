# Leitura de hotkeys do processo em primeiro plano, apenas quando o runtime é legado.
param([Parameter(Mandatory)][int]$TargetId, [Parameter(Mandatory)][string]$Saida)
$ErrorActionPreference = 'Stop'
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class SantVINgKeys {
    [DllImport("user32.dll")] static extern short GetAsyncKeyState(int key);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr window, out uint pid);
    public static bool Held(int key) => GetAsyncKeyState(key) < 0;
    public static uint ForegroundPid() {
        GetWindowThreadProcessId(GetForegroundWindow(), out uint pid);
        return pid;
    }
}
'@
$target = Get-Process -Id $TargetId
$writer = [IO.StreamWriter]::new([IO.File]::Open($Saida, 'CreateNew', 'Write', 'Read'))
$writer.AutoFlush = $true
try {
    $writer.WriteLine('qpc,utc,evento,detalhe')
    $held = @{ 118 = $false; 119 = $false }
    while (-not $target.HasExited) {
        $modifiers = [SantVINgKeys]::Held(0x11) -and [SantVINgKeys]::Held(0x10)
        foreach ($key in 118,119) {
            $down = $modifiers -and [SantVINgKeys]::Held($key)
            if ($down -and -not $held[$key] -and [SantVINgKeys]::ForegroundPid() -eq $TargetId) {
                $eventName = if ($key -eq 118) { 'inicio' } else { 'fim' }
                $writer.WriteLine(('{0},{1:o},{2},pid {3}' -f [Diagnostics.Stopwatch]::GetTimestamp(), [DateTime]::UtcNow, $eventName, $TargetId))
            }
            $held[$key] = $down
        }
        Start-Sleep -Milliseconds 30
    }
} finally {
    $writer.Dispose()
    $target.Dispose()
}
