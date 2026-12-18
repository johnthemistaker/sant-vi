$script:PresentMon = 'C:\Program Files\NVIDIA Corporation\FrameView\bin\PresentMon_x64.exe'
$script:SessionName = 'SantVI_NG_PresentMon'

function Assert-NgStandardUser {
    $user = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
    if ($user.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'Abra este comando em um terminal sem elevação. Somente PresentMon pede UAC.'
    }
}

function Get-NgPresentMon {
    $signature = Get-AuthenticodeSignature -LiteralPath $script:PresentMon
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch '^CN=NVIDIA Corporation(?:,|$)') {
        throw 'A assinatura do PresentMon instalado não é NVIDIA válida.'
    }
    $helpText = (& $script:PresentMon --help 2>&1 | Out-String)
    foreach ($flag in 'process_id','output_file','qpc_time','no_console_stats','no_track_input',
        'session_name','stop_existing_session','terminate_on_proc_exit','terminate_existing_session') {
        if ($helpText -notmatch "(?m)^\s+--$flag(?:\s|$)") { throw "PresentMon não oferece --$flag." }
    }
    (Get-Item -LiteralPath $script:PresentMon).VersionInfo.FileVersion
}

function Start-NgPresentMon([int]$TargetId, [string]$OutputDir, [switch]$SemElevacao) {
    $active = @(Get-Process FrameView*, PresentMon* -ErrorAction SilentlyContinue)
    if ($active) {
        throw "Possível captura dupla. Pare FrameView/PresentMon antes de iniciar: $($active.ProcessName -join ', ')."
    }
    $version = Get-NgPresentMon
    $argsPm = @('--process_id', "$TargetId", '--output_file', ('"{0}"' -f (Join-Path $OutputDir 'presentmon.csv')),
        '--qpc_time', '--no_console_stats', '--no_track_input', '--session_name', $script:SessionName,
        '--stop_existing_session', '--terminate_on_proc_exit')
    if ($SemElevacao) { Write-Host "PresentMon $version (NVIDIA). Diagnóstico sem UAC." }
    else { Write-Host "PresentMon $version (NVIDIA). O Windows pode pedir UAC somente para este coletor." -ForegroundColor Yellow }
    $job = Start-Job -ArgumentList $script:PresentMon, ($argsPm -join ' '), $OutputDir, ([bool]$SemElevacao) -ScriptBlock {
        param($path, $arguments, $dir, $standardUser)
        $ErrorActionPreference = 'Stop'
        $launch = @{ FilePath = $path; ArgumentList = $arguments; PassThru = $true }
        if ($standardUser) {
            $launch.WindowStyle = 'Hidden'
            $launch.RedirectStandardOutput = Join-Path $dir 'presentmon.stdout.log'
            $launch.RedirectStandardError = Join-Path $dir 'presentmon.stderr.log'
        } else {
            $launch.Verb = 'RunAs'
            $launch.WindowStyle = 'Minimized'
        }
        $process = Start-Process @launch
        [pscustomobject]@{ etapa = 'inicio'; pid = $process.Id; utc = [DateTime]::UtcNow.ToString('o') }
        $process.WaitForExit()
        [pscustomobject]@{ etapa = 'fim'; codigo = $process.ExitCode; utc = [DateTime]::UtcNow.ToString('o') }
    }
    $job | Add-Member -NotePropertyName NgOutputDir -NotePropertyValue $OutputDir
    $job | Add-Member -NotePropertyName NgStandardUser -NotePropertyValue ([bool]$SemElevacao)
    $job
}

function Get-NgPresentMonEvents($Job) {
    @(Receive-Job $Job -Keep -ErrorAction SilentlyContinue)
}

function Wait-NgPresentMonStart($Job, [int]$TimeoutSeconds) {
    $wait = [Diagnostics.Stopwatch]::StartNew()
    do {
        $events = Get-NgPresentMonEvents $Job
        $start = $events | Where-Object etapa -eq 'inicio' | Select-Object -First 1
        if ($start) { return $start }
        if ($Job.State -in 'Completed','Failed','Stopped') {
            Receive-Job $Job -Keep -ErrorAction Stop | Out-Null
            throw 'PresentMon saiu sem informar o PID.'
        }
        Start-Sleep -Milliseconds 200
    } while ($wait.Elapsed.TotalSeconds -lt $TimeoutSeconds)
    return $null
}

function Test-NgSession {
    $sessions = & logman.exe query -ets 2>&1
    if ($LASTEXITCODE -ne 0) { throw "logman query -ets falhou ($LASTEXITCODE): $sessions" }
    [bool]($sessions -match ('^\s*' + [regex]::Escape($script:SessionName) + '\s'))
}

function Stop-NgPresentMon($Job, [bool]$TargetExited) {
    if (-not $Job) { return }
    $endArgs = @('--terminate_existing_session', '--session_name', $script:SessionName)
    try {
        $started = Get-NgPresentMonEvents $Job | Where-Object etapa -eq 'inicio'
        if ($Job.State -eq 'Running' -and $started -and $TargetExited) { $null = Wait-Job $Job -Timeout 7 }
        $cleanup = Start-Process -FilePath $script:PresentMon -ArgumentList $endArgs -WindowStyle Hidden -PassThru
        $null = $cleanup.WaitForExit(5000)
        if (Test-NgSession) {
            if ($Job.NgStandardUser) { throw 'A sessão de diagnóstico ainda está ativa e exige limpeza elevada.' }
            $cleanup = Start-Process -FilePath $script:PresentMon -ArgumentList $endArgs -Verb RunAs -WindowStyle Minimized -PassThru
            if (-not $cleanup.WaitForExit(10000) -or (Test-NgSession)) { throw 'A sessão ETW SantVI_NG_PresentMon ficou ativa.' }
        }
        if ($started) { $null = Wait-Job $Job -Timeout 3 }
    } finally {
        try {
            $diagnostic = @(Receive-Job $Job -ErrorAction Continue *>&1)
            ConvertTo-Json -InputObject $diagnostic -Depth 4 | Set-Content -LiteralPath (Join-Path $Job.NgOutputDir 'presentmon-processo.json')
        } finally { Remove-Job $Job -Force }
    }
}

function Start-NgAux([int]$TargetId, [string]$OutputDir, [switch]$GlobalMarks) {
    $pdh = $null
    $smi = $null
    try {
        $pdh = Start-Job -ArgumentList (Join-Path $PSScriptRoot 'coletar-v2.ps1'), $TargetId, (Join-Path $OutputDir 'contadores.csv') -ScriptBlock {
            param($tool, $target, $csv)
            & $tool -GameProcessId $target -IntervalSeconds 1 -StartupWaitSeconds 10 -OutCsv $csv
        }
        $smiPath = (Get-Command nvidia-smi.exe -CommandType Application | Select-Object -First 1).Source
        $smi = Start-Process -FilePath $smiPath -WindowStyle Hidden -PassThru -ArgumentList @(
            '--query-gpu=timestamp,index,utilization.gpu,utilization.memory,memory.used,memory.total,clocks.gr,clocks.mem,power.draw,temperature.gpu,pstate',
            '--format=csv,nounits','-lms','1000','-f', ('"{0}"' -f (Join-Path $OutputDir 'nvidia-smi.csv')))
        $marks = if ($GlobalMarks) {
            Start-Job -ArgumentList (Join-Path $PSScriptRoot 'marcos-externos.ps1'), $TargetId, (Join-Path $OutputDir 'marcos.csv') -ScriptBlock {
                param($tool, $target, $csv)
                & $tool -TargetId $target -Saida $csv
            }
        }
        @{ Pdh = $pdh; Smi = $smi; Marks = $marks; Dir = $OutputDir }
    } catch {
        if ($smi -and -not $smi.HasExited) { $smi.Kill() }
        if ($pdh) { Remove-Job $pdh -Force }
        throw
    }
}

function Stop-NgAux($Aux) {
    if (-not $Aux) { return }
    if ($Aux.Smi -and -not $Aux.Smi.HasExited) { $Aux.Smi.Kill(); $Aux.Smi.WaitForExit() }
    foreach ($name in 'Pdh', 'Marks') {
        $job = $Aux[$name]
        if ($job) {
            $null = Wait-Job $job -Timeout 4
            Receive-Job $job -ErrorAction Continue *>&1 | Out-File -LiteralPath (Join-Path $Aux.Dir "$name.log")
            Remove-Job $job -Force
        }
    }
}
