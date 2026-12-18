[CmdletBinding()]
param(
    [ValidateRange(1,60)][int]$IntervalSeconds = 1,
    [ValidateRange(0,86400)][int]$Samples = 0,
    [ValidateRange(1,86400)][int]$StartupWaitSeconds = 7200,
    [ValidateRange(0,3600)][int]$RestartGraceSeconds = 45,
    [ValidateRange(1,2147483647)][int]$GameProcessId,
    [string]$ProcessName,
    [string]$OutCsv = (Join-Path $PSScriptRoot ("contadores-v2-{0}.csv" -f (Get-Date -Format 'yyyyMMdd-HHmmss')))
)

$ErrorActionPreference = 'Stop'
if ($ProcessName -and $GameProcessId) { throw 'Informe ProcessName ou GameProcessId.' }
. (Join-Path $PSScriptRoot 'processo.ps1')
if (-not ('Medicao.Pdh' -as [type])) { Add-Type -Path (Join-Path $PSScriptRoot 'Pdh.cs') }
$invariant = [Globalization.CultureInfo]::InvariantCulture
$systemPaths = [ordered]@{
    pages_input_sec       = '\Memory\Pages Input/sec'
    page_reads_sec        = '\Memory\Page Reads/sec'
    available_mib         = '\Memory\Available MBytes'
    committed_bytes       = '\Memory\Committed Bytes'
    commit_limit_bytes    = '\Memory\Commit Limit'
    committed_in_use_pct  = '\Memory\% Committed Bytes In Use'
    pagefile_usage_pct    = '\Paging File(_Total)\% Usage'
    disk_c_read_sec       = '\LogicalDisk(C:)\Avg. Disk sec/Read'
    disk_c_read_bytes_sec = '\LogicalDisk(C:)\Disk Read Bytes/sec'
}
$processPaths = [ordered]@{
    process_id                  = '\Process(*)\ID Process'
    proc_page_faults_sec        = '\Process(*)\Page Faults/sec'
    proc_working_set_bytes      = '\Process(*)\Working Set'
    proc_working_set_priv_bytes = '\Process(*)\Working Set - Private'
    proc_private_bytes          = '\Process(*)\Private Bytes'
    proc_io_read_bytes_sec      = '\Process(*)\IO Read Bytes/sec'
    proc_io_write_bytes_sec     = '\Process(*)\IO Write Bytes/sec'
    proc_cpu_pct                = '\Process(*)\% Processor Time'
    proc_threads                = '\Process(*)\Thread Count'
}
$gpuPaths = [ordered]@{
    gpu_dedicated_bytes   = '\GPU Process Memory(*)\Dedicated Usage'
    gpu_shared_bytes      = '\GPU Process Memory(*)\Shared Usage'
    gpu_engine_usage_pct  = '\GPU Engine(*)\Utilization Percentage'
}

function Write-CounterRow($Metric, $TargetId, $Instance, $Sample, [uint32]$MissingStatus = [Medicao.Pdh]::NoInstance) {
    $status = $MissingStatus
    $value = ''
    if ($null -ne $Sample) {
        $status = $Sample.Status
        if ($status -le 1) { $value = $Sample.Number.ToString('R', $invariant) }
    }
    $writer.WriteLine(('{0},{1},{2},"{3}",{4},{5}' -f $utc, $Metric, $TargetId, $Instance.Replace('"', '""'), $value, $status))
}

$query = [Medicao.Pdh]::new()
$writer = $null
$target = $null
try {
    foreach ($table in @($systemPaths, $processPaths)) {
        foreach ($counter in $table.GetEnumerator()) { $query.Add($counter.Key, $counter.Value) }
    }
    $gpuUnavailable = @{}
    foreach ($counter in $gpuPaths.GetEnumerator()) {
        try { $query.Add($counter.Key, $counter.Value) }
        catch {
            if ($_.Exception.Message -notmatch 'PDH 0x([0-9A-F]{8})') { throw }
            $gpuUnavailable[$counter.Key] = [Convert]::ToUInt32($Matches[1], 16)
            Write-Warning $_.Exception.Message
        }
    }

    $absolute = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutCsv)
    $stream = [IO.File]::Open($absolute, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::Read)
    $writer = [IO.StreamWriter]::new($stream, [Text.UTF8Encoding]::new($true))
    $writer.WriteLine('utc,metric,pid,instance,value,status')
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $null = $query.Collect()
    $next = $clock.Elapsed.TotalSeconds + $IntervalSeconds
    $lastSeen = $null
    $ticks = 0
    Write-Host "Coletando em $absolute"
    while (-not $Samples -or $ticks -lt $Samples) {
        $delay = $next - $clock.Elapsed.TotalSeconds
        if ($delay -gt 0) { Start-Sleep -Milliseconds ([int][Math]::Ceiling(1000 * $delay)) }

        if ($target -and $target.HasExited) { $target.Dispose(); $target = $null }
        if (-not $target) {
            $target = Find-TargetProcess -ProcessName $ProcessName -GameProcessId $GameProcessId
            if ($target) { Write-Host "PID $($target.Id) selecionado ($([DateTime]::UtcNow.ToString('o')))" }
        }
        if ($target) {
            $lastSeen = $clock.Elapsed.TotalSeconds
        } elseif ($null -eq $lastSeen) {
            if ($clock.Elapsed.TotalSeconds -ge $StartupWaitSeconds) { throw 'O processo alvo não apareceu.' }
        } elseif ($GameProcessId -or ($clock.Elapsed.TotalSeconds - $lastSeen) -ge $RestartGraceSeconds) {
            break
        }

        $utc = $query.Collect().ToString('o', $invariant)
        foreach ($key in $systemPaths.Keys) { Write-CounterRow $key '' '' ($query.Read($key)) }
        if ($target) {
            $targetId = $target.Id
            $idRows = @($query.ReadInstances('process_id') | Where-Object { $_.Status -le 1 -and $_.Number -eq $targetId })
            $instance = if ($idRows.Count -eq 1) { $idRows[0].Instance } else { '' }
            foreach ($key in $processPaths.Keys) {
                if ($key -eq 'process_id') { continue }
                $sample = if ($instance) {
                    $query.ReadInstances($key) | Where-Object { $_.Instance -eq $instance } |
                        Select-Object -First 1
                }
                Write-CounterRow $key $targetId $instance $sample
            }

            foreach ($key in $gpuPaths.Keys) {
                $engine = $key -eq 'gpu_engine_usage_pct'
                $rows = @()
                $failure = [Medicao.Pdh]::NoInstance
                if ($gpuUnavailable.ContainsKey($key)) {
                    $failure = $gpuUnavailable[$key]
                } else {
                    $all = $query.ReadInstances($key)
                    if ($all.Count -eq 1 -and -not $all[0].Instance) { $failure = $all[0].Status }
                    $rows = @($all | Where-Object { $_.Instance -like "pid_$($targetId)_*" })
                }
                if (-not $engine) {
                    if (-not $rows.Count) { Write-CounterRow $key $targetId '' $null $failure }
                    foreach ($sample in $rows) { Write-CounterRow $key $targetId $sample.Instance $sample }
                    continue
                }
                foreach ($type in '3d', 'copy', 'compute') {
                    $metric = "gpu_engine_$($type)_pct"
                    $selected = @($rows | Where-Object Instance -match "_engtype_$($type)(?:_\d+)?$")
                    if (-not $selected.Count) { Write-CounterRow $metric $targetId '' $null $failure }
                    foreach ($sample in $selected) { Write-CounterRow $metric $targetId $sample.Instance $sample }
                }
            }
        }
        $writer.Flush()
        $ticks++
        $next += $IntervalSeconds
        if ($next -lt $clock.Elapsed.TotalSeconds) { $next = $clock.Elapsed.TotalSeconds + $IntervalSeconds }
    }
    Write-Host "$ticks amostras; coleta encerrada."
} finally {
    if ($target) { $target.Dispose() }
    if ($writer) { $writer.Dispose() }
    $query.Dispose()
}
