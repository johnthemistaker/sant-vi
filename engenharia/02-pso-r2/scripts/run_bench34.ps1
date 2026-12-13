param(
    [int]$TimeoutSec = 180
)
. "$PSScriptRoot/../env.ps1"
$now = Get-Date
if($now.Hour -gt 9 -or ($now.Hour -eq 9 -and $now.Minute -ge 45)){
    throw "Safety cutoff reached ($($now.ToString('HH:mm')) >= 09:45, window ends 10:08); aborting heavy bench."
}
Assert-FreeQueue

$exe = "$w/bench-34-target/debug/bench-34.exe"
if(!(Test-Path $exe)){ throw "Missing $exe" }

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class WinMemB34 {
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

# 1. Build signed SANT3 delta plan (exact 34 historical entries added by resident-34.s3 over baseline resident.s3)
$rawDelta = "$w/temp/resident-34-delta.raw.txt"
$signedDelta = "$w/temp/resident-34-delta.s3"
python -B -c "import json; from pathlib import Path; d=json.loads(Path('S:/Sant-VI-dev/engenharia/02-pso-r2/evidence/resident34-selection.json').read_text(encoding='utf-8')); Path(r'$rawDelta').write_text('\n'.join(d['delta_entries'])+'\n', encoding='utf-8')"
if($LASTEXITCODE){ throw "failed writing raw delta" }
& $exe sign-delta $rawDelta $signedDelta
if($LASTEXITCODE){ throw "sign-delta failed" }

# 2. Prepare clean disposable cache on S: (read-only copy of seed created-pipelines.bin + created-shaders.bin; empty drawn/quad)
$cacheRoot = "$w/temp/bench-34-cache"
if(Test-Path $cacheRoot){ Remove-Item -Recurse -Force $cacheRoot }
New-Item -ItemType Directory -Force "$cacheRoot/shaders","$cacheRoot/pipelines" | Out-Null
Copy-Item "$w/temp/seed32-catalog/created-pipelines.bin" "$cacheRoot/pipelines/created-pipelines.bin" -Force
Copy-Item "$w/temp/seed32-catalog/created-shaders.bin" "$cacheRoot/pipelines/created-shaders.bin" -Force
"" | Set-Content -NoNewline -Encoding ASCII "$cacheRoot/pipelines/drawn-pipelines.txt"
"" | Set-Content -NoNewline -Encoding ASCII "$cacheRoot/pipelines/quad-pipelines.txt"

# Copy Agility SDK D3D12 folder beside bench-34.exe if present in baseline/controle-01.zip? No, check system D3D12 first; also pass LARP_SHADER_REPLACE
$manifest = Get-Content "$w/../baseline-0175fa2/BASELINE.json" -Raw | ConvertFrom-Json
foreach($k in $manifest.profile.psobject.Properties){ [Environment]::SetEnvironmentVariable($k.Name, $k.Value, 'Process') }
$env:LARP_NVPROFILE_READONLY = '1'
$env:LARP_SHADER_REPLACE = "$w/src/target/shader-replace"
$env:LARP_S3_PLAN = $signedDelta
$env:LARP_S3_COMPUTE = '0'
$env:LARP_S32_FRONTIER = '0'
$env:LARP_S02_PREWARM = '0'
$env:LARP_S02_BOOST_MAKER = '0'
$env:LARP_PIPELINE_WORKERS = '4'
$env:LARP_IN_WORLD_PIPELINE_WORKERS = '2'
$env:LARP_WARM_MANIFEST = '1'
$env:RUST_LOG = 'info'

function Run-Pass([string]$label, [int]$limitSec){
    $tNow = Get-Date
    if($tNow.Hour -gt 9 -or ($tNow.Hour -eq 9 -and $tNow.Minute -ge 50)){
        throw "Cutoff reached before $label ($($tNow.ToString('HH:mm')))"
    }
    Assert-FreeQueue
    $psi = [System.Diagnostics.ProcessStartInfo]::new()
    $psi.FileName = $exe
    $psi.Arguments = "warm `"$cacheRoot`""
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.CreateNoWindow = $true
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $p = [System.Diagnostics.Process]::Start($psi)
    $outTask = $p.StandardOutput.ReadToEndAsync()
    $errTask = $p.StandardError.ReadToEndAsync()
    $ok = $p.WaitForExit($limitSec * 1000)
    $sw.Stop()
    if(!$ok){
        try { $p.Kill() } catch {}
        $p.Dispose()
        throw "Timeout ($limitSec s) on $label"
    }
    $mem = [WinMemB34]::GetPeak($p.Handle)
    $rc = $p.ExitCode
    $stdout = $outTask.Result
    $stderr = $errTask.Result
    $p.Dispose()
    $logPath = "$w/logs/bench34-$label.log"
    ($stdout + "`n--- STDERR ---`n" + $stderr) | Set-Content -Encoding UTF8 $logPath
    $wsMiB = [math]::Round($mem[0] / 1048576.0, 2)
    $cmMiB = [math]::Round($mem[1] / 1048576.0, 2)
    Write-Host ("[{0}] rc={1} wall={2}ms peak_ws={3}MiB peak_commit={4}MiB" -f $label,$rc,[math]::Round($sw.Elapsed.TotalMilliseconds,1),$wsMiB,$cmMiB)
    if($rc -ne 0){
        Get-Content $logPath -Tail 30
        throw "$label exited rc=$rc"
    }
    [pscustomobject]@{
        label = $label
        rc = $rc
        wall_ms = [math]::Round($sw.Elapsed.TotalMilliseconds, 1)
        peak_ws_mib = $wsMiB
        peak_commit_mib = $cmMiB
    }
}

$p1 = Run-Pass 'delta-pass1-cold' $TimeoutSec
$p2 = Run-Pass 'delta-pass2-warm' 90

$blobsDir = "$cacheRoot/pipelines/blobs"
$blobFiles = if(Test-Path $blobsDir){ Get-ChildItem $blobsDir -Recurse -File } else { @() }
$blobBytes = ($blobFiles | Measure-Object Length -Sum).Sum
$wmPath = "$cacheRoot/pipelines/warm-manifest.bin"
$wmBytes = if(Test-Path $wmPath){ (Get-Item $wmPath).Length } else { 0 }

$meta = [pscustomobject]@{
    timestamp = (Get-Date -Format o)
    pass1 = $p1
    pass2 = $p2
    disposable_blobs_count = $blobFiles.Count
    disposable_blobs_bytes = [int64]($blobBytes)
    warm_manifest_bytes = [int64]($wmBytes)
}
$meta | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 "$w/evidence/bench34-run-meta.json"
python -B "$w/scripts/analyze_bench34.py"
if($LASTEXITCODE){ throw "analyze_bench34 failed" }
