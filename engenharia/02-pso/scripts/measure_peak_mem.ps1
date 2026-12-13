param(
    [int]$Pairs = 3
)
. "$PSScriptRoot/../env.ps1"
(Get-Process -Id $PID).ProcessorAffinity=[intptr]5

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class WinMem {
    [StructLayout(LayoutKind.Sequential)]
    public struct PROCESS_MEMORY_COUNTERS {
        public uint cb;
        public uint PageFaultCount;
        public UIntPtr PeakWorkingSetSize;
        public UIntPtr WorkingSetSize;
        public UIntPtr QuotaPeakPagedPoolUsage;
        public UIntPtr QuotaPagedPoolUsage;
        public UIntPtr QuotaPeakNonPagedPoolUsage;
        public UIntPtr QuotaNonPagedPoolUsage;
        public UIntPtr PagefileUsage;
        public UIntPtr PeakPagefileUsage;
    }
    [DllImport("psapi.dll", SetLastError = true)]
    public static extern bool GetProcessMemoryInfo(IntPtr hProcess, out PROCESS_MEMORY_COUNTERS counters, uint size);
    public static ulong[] GetPeak(IntPtr handle) {
        PROCESS_MEMORY_COUNTERS c = new PROCESS_MEMORY_COUNTERS();
        c.cb = (uint)Marshal.SizeOf(typeof(PROCESS_MEMORY_COUNTERS));
        if (!GetProcessMemoryInfo(handle, out c, c.cb)) return new ulong[] { 0, 0 };
        return new ulong[] { c.PeakWorkingSetSize.ToUInt64(), c.PeakPagefileUsage.ToUInt64() };
    }
}
"@

$ctrl = (Get-ChildItem "$w/../01-cpu-r2/target/release/deps/larp_gpu-*.exe" | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
$cand = (Get-ChildItem "$w/target/release/deps/larp_gpu-*.exe" | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
$lab = "S:/Sant-VI-dev/fase32-20261212"
$fixA = "$w/temp/bench-A/offline-plan"
$fixB = "$w/temp/bench-B/offline-plan"
$manifest = Get-Content "$w/../baseline-0175fa2/BASELINE.json" -Raw | ConvertFrom-Json
foreach($k in $manifest.profile.psobject.Properties){ [Environment]::SetEnvironmentVariable($k.Name, $k.Value, 'Process') }

function Measure-Peak([string]$exe, [string]$fixture, [string]$tag, [int]$idx){
    Assert-FreeQueue
    $env:S32_FIXTURE = $fixture
    $env:S32_CHUNKS = "$fixture/chunks.txt"
    $env:S32_DXIL = "$lab/gpu-matrix/095d38c/mesh-corpus"
    $psi = [System.Diagnostics.ProcessStartInfo]::new()
    $psi.FileName = $exe
    $psi.Arguments = "--test-threads=1 --nocapture --ignored s32_catalog"
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.CreateNoWindow = $true
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $p = [System.Diagnostics.Process]::Start($psi)
    try {
        $p.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::Idle
        $p.ProcessorAffinity = [intptr]5
    } catch {}
    $outTask = $p.StandardOutput.ReadToEndAsync()
    $errTask = $p.StandardError.ReadToEndAsync()
    $p.WaitForExit()
    $sw.Stop()
    $mem = [WinMem]::GetPeak($p.Handle)
    $rc = $p.ExitCode
    $null = $outTask.Result
    $null = $errTask.Result
    $p.Dispose()
    if($rc -ne 0){ throw "failed $tag $idx rc=$rc" }
    [pscustomobject]@{
        pair = $idx
        arm = $tag
        wall_ms = [math]::Round($sw.Elapsed.TotalMilliseconds, 3)
        peak_ws_mib = [math]::Round($mem[0] / 1048576.0, 2)
        peak_commit_mib = [math]::Round($mem[1] / 1048576.0, 2)
    }
}

$out = @()
for($i = 1; $i -le $Pairs; $i++){
    if(($i % 2) -eq 1){
        $rA = Measure-Peak $ctrl $fixA 'A_ctrl_ed6e329' $i
        $rB = Measure-Peak $cand $fixB 'B_cand_sant02' $i
    } else {
        $rB = Measure-Peak $cand $fixB 'B_cand_sant02' $i
        $rA = Measure-Peak $ctrl $fixA 'A_ctrl_ed6e329' $i
    }
    $out += $rA; $out += $rB
    Write-Host ("Mem Pair {0}: A ws={1}MiB commit={2}MiB | B ws={3}MiB commit={4}MiB" -f $i,$rA.peak_ws_mib,$rA.peak_commit_mib,$rB.peak_ws_mib,$rB.peak_commit_mib)
}
$out | ConvertTo-Json -Depth 3 | Set-Content -Encoding UTF8 "$w/evidence/catalog-peak-mem.json"
