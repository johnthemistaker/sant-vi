param(
    [int]$Pairs = 10,
    [int]$AAPairs = 3
)
. "$PSScriptRoot/env.ps1"
New-Item -ItemType Directory -Force "$w/logs","$w/temp","$w/evidence" | Out-Null
(Get-Process -Id $PID).ProcessorAffinity=[intptr]5

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class WinMemBench {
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
if(!$ctrl -or !$cand){ throw "Missing runner: ctrl=$ctrl cand=$cand" }

$lab = "S:/Sant-VI-dev/fase32-20261212"
$fixA = "$w/temp/bench-A/offline-plan"
$fixB = "$w/temp/bench-B/offline-plan"
foreach($fx in $fixA, $fixB){
    New-Item -ItemType Directory -Force $fx | Out-Null
    Get-ChildItem "$lab/offline-plan" -File | Where-Object Name -NotLike 'selected-*' | Copy-Item -Destination $fx -Force
}

$manifest = Get-Content "$w/../baseline-0175fa2/BASELINE.json" -Raw | ConvertFrom-Json
foreach($k in $manifest.profile.psobject.Properties){ [Environment]::SetEnvironmentVariable($k.Name, $k.Value, 'Process') }
$inv = [System.Globalization.CultureInfo]::InvariantCulture

function Run-One([string]$exe, [string]$fixture, [string]$tag, [int]$idx, [string]$phase){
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
    $mem = [WinMemBench]::GetPeak($p.Handle)
    $stdout = $outTask.Result
    $stderr = $errTask.Result
    $rc = $p.ExitCode
    $p.Dispose()
    if($rc -ne 0){
        throw "s32_catalog failed ($phase/$tag/$idx) rc=$rc`n$stdout`n$stderr"
    }
    $combined = $stdout + "`n" + $stderr
    $selUs = [regex]::Matches($combined, 'S32 SELECT \d+ \d+ \d+ \d+ (\d+)') | ForEach-Object { [int64]$_.Groups[1].Value }
    if($selUs.Count -lt 1){
        throw "No S32 SELECT lines captured ($phase/$tag/$idx)"
    }
    $sumUs = ($selUs | Measure-Object -Sum).Sum
    $meanUs = ($selUs | Measure-Object -Average).Average
    $firstUs = $selUs[0]
    [pscustomobject]@{
        phase = $phase
        pair = $idx
        arm = $tag
        wall_ms = ([math]::Round($sw.Elapsed.TotalMilliseconds, 3)).ToString("F3", $inv)
        select_calls = $selUs.Count
        select_sum_ms = ([math]::Round($sumUs / 1000.0, 3)).ToString("F3", $inv)
        select_mean_ms = ([math]::Round($meanUs / 1000.0, 3)).ToString("F3", $inv)
        select_first_ms = ([math]::Round($firstUs / 1000.0, 3)).ToString("F3", $inv)
        peak_ws_mib = ([math]::Round($mem[0] / 1048576.0, 2)).ToString("F2", $inv)
        peak_commit_mib = ([math]::Round($mem[1] / 1048576.0, 2)).ToString("F2", $inv)
    }
}

Write-Host "Warming up OS page cache (1x A, 1x B)..."
$null = Run-One $ctrl $fixA 'A' 0 'warmup'
$null = Run-One $cand $fixB 'B' 0 'warmup'

$rows = [System.Collections.Generic.List[object]]::new()
for($i = 1; $i -le $AAPairs; $i++){
    $r1 = Run-One $ctrl $fixA 'A1' $i 'AA'
    $r2 = Run-One $ctrl $fixA 'A2' $i 'AA'
    $rows.Add($r1); $rows.Add($r2)
    Write-Host ("AA pair {0}: A1 wall={1}ms sel={2}ms ws={3}MiB | A2 wall={4}ms sel={5}ms ws={6}MiB" -f $i,$r1.wall_ms,$r1.select_sum_ms,$r1.peak_ws_mib,$r2.wall_ms,$r2.select_sum_ms,$r2.peak_ws_mib)
}
for($i = 1; $i -le $Pairs; $i++){
    if(($i % 2) -eq 1){
        $rA = Run-One $ctrl $fixA 'A_ctrl_ed6e329' $i 'AB'
        $rB = Run-One $cand $fixB 'B_cand_sant02' $i 'AB'
    } else {
        $rB = Run-One $cand $fixB 'B_cand_sant02' $i 'BA'
        $rA = Run-One $ctrl $fixA 'A_ctrl_ed6e329' $i 'BA'
    }
    $rows.Add($rA); $rows.Add($rB)
    Write-Host ("Pair {0:D2} ({1}): A wall={2}ms sel={3}ms ws={4}MiB | B wall={5}ms sel={6}ms ws={7}MiB" -f $i,$rA.phase,$rA.wall_ms,$rA.select_sum_ms,$rA.peak_ws_mib,$rB.wall_ms,$rB.select_sum_ms,$rB.peak_ws_mib)
}

foreach($fx in $fixA, $fixB){
    foreach($file in Get-ChildItem "$fx/selected-*.txt"){
        if((Get-FileHash $file.FullName).Hash -ne (Get-FileHash "$lab/offline-plan/$($file.Name)").Hash){
            throw "Hash mismatch after benchmark: $($file.FullName)"
        }
    }
}
$rows | Export-Csv -NoTypeInformation -Encoding UTF8 -Path "$w/evidence/catalog-abba.csv"
python -B "$w/scripts/summarize_catalog_bench.py"
if($LASTEXITCODE){ throw "summarize_catalog_bench failed" }
