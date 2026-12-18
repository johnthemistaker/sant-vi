param(
    [Parameter(Mandatory)][int]$TargetId,
    [Parameter(Mandatory)][string]$Run,
    [Parameter(Mandatory)][ValidatePattern('^SantVI_C2_[a-f0-9]{32}$')][string]$Session,
    [switch]$Stop,
    [string]$BinDir = (Join-Path $PSScriptRoot 'presentmon')
)
$ErrorActionPreference = 'Stop'
$exe = Join-Path $BinDir 'PresentMon-2.6.1-x64.exe'
$expected = '809c339627136cb618b1c702a330045614d90bed42a9a4c74f0d817d8142845a'
$Run = (Resolve-Path -LiteralPath $Run).Path
$log = if ($Stop) { 'presentmon.stop' } else { 'presentmon' }
$rc = 1
try {
    if ((Get-FileHash -LiteralPath $exe).Hash -ne $expected) { throw 'SHA-256 do PresentMon divergente.' }
    $argsList = @('--session_name', $Session)
    if ($Stop) {
        $argsList += '--terminate_existing_session'
    } else {
        $argsList += @('--process_id', "$TargetId", '--output_file', (Join-Path $Run 'presentmon.csv'),
            '--qpc_time', '--v2_metrics', '--no_console_stats', '--no_track_input', '--terminate_on_proc_exit')
    }

    $info = [Diagnostics.ProcessStartInfo]::new($exe)
    $info.UseShellExecute = $false
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    foreach ($argument in $argsList) { $info.ArgumentList.Add($argument) }
    $stdout = [IO.File]::Open((Join-Path $Run "$log.stdout.log"), 'CreateNew')
    try {
        $stderr = [IO.File]::Open((Join-Path $Run "$log.stderr.log"), 'CreateNew')
        try {
            $p = [Diagnostics.Process]::Start($info)
            try {
                $out = $p.StandardOutput.BaseStream.CopyToAsync($stdout)
                $err = $p.StandardError.BaseStream.CopyToAsync($stderr)
                $p.WaitForExit()
                [Threading.Tasks.Task]::WaitAll(@($out, $err))
                $rc = $p.ExitCode
            } finally { $p.Dispose() }
        } finally { $stderr.Dispose() }
    } finally { $stdout.Dispose() }
} catch {
    $_ | Out-String | Set-Content -LiteralPath (Join-Path $Run "$log.wrapper-error.txt")
} finally {
    $rc | Set-Content -LiteralPath (Join-Path $Run "$log.exit.txt")
}
exit $rc
