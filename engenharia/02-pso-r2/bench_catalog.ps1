param(
    [int]$Pairs = 10,
    [int]$AAPairs = 3,
    [int]$StartupRuns = 10
)
. "$PSScriptRoot/env.ps1"
New-Item -ItemType Directory -Force "$w/logs","$w/temp","$w/evidence" | Out-Null
(Get-Process -Id $PID).ProcessorAffinity=[intptr]5

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class WinMemR2 {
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
    Get-ChildItem $fx -Filter 'selected-*.txt' -ErrorAction SilentlyContinue | Remove-Item -Force
    Get-ChildItem "$lab/offline-plan" -File | Where-Object Name -NotLike 'selected-*' | Copy-Item -Destination $fx -Force
}

$seedDir = "$w/temp/seed32-catalog"
if(!(Test-Path "$seedDir/created-shaders.bin")){
    New-Item -ItemType Directory -Force $seedDir | Out-Null
    Copy-Item "C:/Sant-VI-dev/manual-5c6e86d/partida/cache/pipelines/created-pipelines.bin" "$seedDir/created-pipelines.bin" -Force
    Copy-Item "C:/Sant-VI-dev/manual-5c6e86d/partida/cache/pipelines/created-shaders.bin" "$seedDir/created-shaders.bin" -Force
    Copy-Item "$w/../auditoria-32-20261212/resident.s3" "$seedDir/resident.s3" -Force
    Copy-Item "$w/data/seed32-drawn-pipelines.txt" "$seedDir/drawn-pipelines.txt" -Force
    Copy-Item "$w/data/seed32-quad-pipelines.txt" "$seedDir/quad-pipelines.txt" -Force
}

$manifest = Get-Content "$w/../baseline-0175fa2/BASELINE.json" -Raw | ConvertFrom-Json
foreach($k in $manifest.profile.psobject.Properties){ [Environment]::SetEnvironmentVariable($k.Name, $k.Value, 'Process') }
$inv = [System.Globalization.CultureInfo]::InvariantCulture

function Run-Catalog([string]$exe, [string]$fixture, [string]$tag, [int]$idx, [string]$phase){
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
    $mem = [WinMemR2]::GetPeak($p.Handle)
    $stdout = $outTask.Result
    $stderr = $errTask.Result
    $rc = $p.ExitCode
    $p.Dispose()
    if($rc -ne 0){ throw "s32_catalog failed ($phase/$tag/$idx) rc=$rc`n$stdout`n$stderr" }
    $combined = $stdout + "`n" + $stderr
    $matches = [regex]::Matches($combined, 'S32 SELECT (\d+) (\d+) (\d+) (\d+) (\d+)')
    if($matches.Count -ne 18){ throw "Expected 18 S32 SELECT lines, got $($matches.Count)" }
    $selUs = @()
    $sel0_640_us = -1L
    foreach($m in $matches){
        $r = [int]$m.Groups[1].Value
        $cap = [int]$m.Groups[4].Value
        $us = [int64]$m.Groups[5].Value
        $selUs += $us
        if($r -eq 0 -and $cap -eq 640){ $sel0_640_us = $us }
    }
    if($sel0_640_us -lt 0){ throw "Missing round 0 cap 640 line" }
    $wallMs = $sw.Elapsed.TotalMilliseconds
    $sumMs = (($selUs | Measure-Object -Sum).Sum) / 1000.0
    $meanMs = (($selUs | Measure-Object -Average).Average) / 1000.0
    $readEstMs = $wallMs - $sumMs
    [pscustomobject]@{
        phase = $phase
        pair = $idx
        arm = $tag
        wall_ms = $wallMs.ToString("F3", $inv)
        select_calls = $selUs.Count
        select_sum_ms = $sumMs.ToString("F3", $inv)
        select_mean_ms = $meanMs.ToString("F3", $inv)
        select_0_640_ms = ($sel0_640_us / 1000.0).ToString("F3", $inv)
        startup_read_est_ms = $readEstMs.ToString("F3", $inv)
        peak_ws_mib = ($mem[0] / 1048576.0).ToString("F2", $inv)
        peak_commit_mib = ($mem[1] / 1048576.0).ToString("F2", $inv)
    }
}

Write-Host "Warming up OS page cache (1x A, 1x B)..."
$null = Run-Catalog $ctrl $fixA 'A' 0 'warmup'
$null = Run-Catalog $cand $fixB 'B' 0 'warmup'

$rows = [System.Collections.Generic.List[object]]::new()
for($i = 1; $i -le $AAPairs; $i++){
    $r1 = Run-Catalog $ctrl $fixA 'A1' $i 'AA'
    $r2 = Run-Catalog $ctrl $fixA 'A2' $i 'AA'
    $rows.Add($r1); $rows.Add($r2)
    Write-Host ("AA {0}: A1 wall={1}ms sel={2}ms sel640={3}ms readEst={4}ms ws={5}MiB | A2 wall={6}ms sel={7}ms" -f $i,$r1.wall_ms,$r1.select_sum_ms,$r1.select_0_640_ms,$r1.startup_read_est_ms,$r1.peak_ws_mib,$r2.wall_ms,$r2.select_sum_ms)
}
for($i = 1; $i -le $Pairs; $i++){
    if(($i % 2) -eq 1){
        $rA = Run-Catalog $ctrl $fixA 'A_ctrl_ed6e329' $i 'AB'
        $rB = Run-Catalog $cand $fixB 'B_cand_r2' $i 'AB'
    } else {
        $rB = Run-Catalog $cand $fixB 'B_cand_r2' $i 'BA'
        $rA = Run-Catalog $ctrl $fixA 'A_ctrl_ed6e329' $i 'BA'
    }
    $rows.Add($rA); $rows.Add($rB)
    Write-Host ("Pair {0:D2} ({1}): A wall={2} sel640={3} readEst={4} ws={5} | B wall={6} sel640={7} readEst={8} ws={9}" -f $i,$rA.phase,$rA.wall_ms,$rA.select_0_640_ms,$rA.startup_read_est_ms,$rA.peak_ws_mib,$rB.wall_ms,$rB.select_0_640_ms,$rB.startup_read_est_ms,$rB.peak_ws_mib)
}

foreach($fx in $fixA, $fixB){
    foreach($file in Get-ChildItem "$fx/selected-*.txt"){
        if((Get-FileHash $file.FullName).Hash -ne (Get-FileHash "$lab/offline-plan/$($file.Name)").Hash){
            throw "Hash mismatch after benchmark: $($file.FullName)"
        }
    }
}
$rows | Export-Csv -NoTypeInformation -Encoding UTF8 -Path "$w/evidence/catalog-abba.csv"

# Part 2: Standalone single-startup breakdown on candidate R2 (read, keys, frontier 640, prewarm 640)
function Run-Startup([string]$dataset, [string]$dir, [int]$idx){
    Assert-FreeQueue
    $env:S02_CATALOG_DIR = $dir
    $psi = [System.Diagnostics.ProcessStartInfo]::new()
    $psi.FileName = $cand
    $psi.Arguments = "--test-threads=1 --nocapture --ignored s02_catalog_startup_and_prewarm_equiv"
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
    $mem = [WinMemR2]::GetPeak($p.Handle)
    $stdout = $outTask.Result
    $stderr = $errTask.Result
    $rc = $p.ExitCode
    $p.Dispose()
    if($rc -ne 0){ throw "startup bench failed ($dataset/$idx) rc=$rc`n$stdout`n$stderr" }
    $combined = $stdout + "`n" + $stderr
    $m = [regex]::Match($combined, 'S02 STARTUP rows=(\d+) containers=(\d+) read_us=(\d+) keys_us=(\d+) frontier_640_n=(\d+) frontier_640_us=(\d+) prewarm_640_n=(\d+) prewarm_640_us=(\d+) cull_hits=(\d+) bake_hits=(\d+)')
    if(!$m.Success){ throw "Missing S02 STARTUP line ($dataset/$idx)`n$combined" }
    [pscustomobject]@{
        dataset = $dataset
        run = $idx
        rows = [int]$m.Groups[1].Value
        containers = [int]$m.Groups[2].Value
        read_ms = ([int64]$m.Groups[3].Value / 1000.0).ToString("F3", $inv)
        keys_ms = ([int64]$m.Groups[4].Value / 1000.0).ToString("F3", $inv)
        frontier_640_n = [int]$m.Groups[5].Value
        frontier_640_ms = ([int64]$m.Groups[6].Value / 1000.0).ToString("F3", $inv)
        prewarm_640_n = [int]$m.Groups[7].Value
        prewarm_640_ms = ([int64]$m.Groups[8].Value / 1000.0).ToString("F3", $inv)
        cull_hits = [int]$m.Groups[9].Value
        bake_hits = [int]$m.Groups[10].Value
        wall_ms = $sw.Elapsed.TotalMilliseconds.ToString("F3", $inv)
        peak_ws_mib = ($mem[0] / 1048576.0).ToString("F2", $inv)
        peak_commit_mib = ($mem[1] / 1048576.0).ToString("F2", $inv)
    }
}

$srows = [System.Collections.Generic.List[object]]::new()
foreach($ds in @(@('offline-plan', $fixB), @('seed32', $seedDir))){
    $null = Run-Startup $ds[0] $ds[1] 0
    for($i = 1; $i -le $StartupRuns; $i++){
        $sr = Run-Startup $ds[0] $ds[1] $i
        $srows.Add($sr)
        Write-Host ("Startup {0} #{1:D2}: read={2}ms keys={3}ms front640={4}ms pw640={5}ms ws={6}MiB cull={7} bake={8}" -f $sr.dataset,$sr.run,$sr.read_ms,$sr.keys_ms,$sr.frontier_640_ms,$sr.prewarm_640_ms,$sr.peak_ws_mib,$sr.cull_hits,$sr.bake_hits)
    }
}
Remove-Item Env:S02_CATALOG_DIR -ErrorAction SilentlyContinue
$srows | Export-Csv -NoTypeInformation -Encoding UTF8 -Path "$w/evidence/startup-breakdown.csv"

python -B "$w/scripts/summarize_bench_r2.py"
if($LASTEXITCODE){ throw "summarize_bench_r2 failed" }
