# Funções usadas pelo launcher de medição e pelo teste DXGI.
function Assert-C2StandardUser {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    if ($principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'Execute o processo alvo e o launcher em uma sessão sem elevação.'
    }
}

function Start-C2Process($Exe, [string[]]$Arguments, $Run, $Name, $WorkingDirectory, $Environment) {
    # Os argumentos aqui são caminhos Windows e literais gerados localmente.
    $quoted = foreach ($arg in $Arguments) {
        if ($arg.Contains('"')) { throw "Argumento contém aspas: $arg" }
        '"' + ($arg -replace '(\\+)$', '$1$1') + '"'
    }
    $params = @{
        FilePath = $Exe; ArgumentList = ($quoted -join ' '); PassThru = $true; NoNewWindow = $true
        RedirectStandardOutput = Join-Path $Run "$Name.stdout.log"
        RedirectStandardError = Join-Path $Run "$Name.stderr.log"
    }
    if ($WorkingDirectory) { $params.WorkingDirectory = $WorkingDirectory }
    if ($Environment) { $params.Environment = $Environment }
    Start-Process @params
}

function Get-C2Pwsh { Join-Path $PSHOME 'pwsh.exe' }

function Start-C2PresentMon($Target, $Run, [string]$Session, [switch]$Elevate, [switch]$Stop) {
    $arguments = @('-NoProfile', '-File', ('"{0}"' -f (Join-Path $PSScriptRoot 'presentmon.ps1')),
        '-TargetId', "$($Target.Id)", '-Run', ('"{0}"' -f $Run), '-Session', $Session)
    if ($script:C2PresentMonDir) { $arguments += @('-BinDir', ('"{0}"' -f $script:C2PresentMonDir)) }
    if ($Stop) { $arguments += '-Stop' }
    $params = @{FilePath = Get-C2Pwsh; ArgumentList = $arguments; PassThru = $true }
    if ($Elevate) {
        Write-Host 'O Windows pode pedir elevação somente para o PresentMon.'
        $params.Verb = 'RunAs'
    } else {
        $params.NoNewWindow = $true
    }
    Start-Process @params
}

function Test-C2Etw($Session) {
    $text = & logman.exe query -ets 2>&1
    if ($LASTEXITCODE) { throw "Não foi possível enumerar sessões ETW: $($text -join ' ')" }
    [bool]($text -match ('^' + [regex]::Escape($Session) + '\s'))
}

function Wait-C2Capture($Target, $Capture, $Session) {
    for ($i = 0; $i -lt 80; $i++) {
        if ($Target.HasExited) { throw 'Processo alvo terminou antes da captura.' }
        if ($Capture.HasExited) { throw "PresentMon saiu durante a abertura. Código $($Capture.ExitCode)." }
        if (Test-C2Etw $Session) { return }
        Start-Sleep -Milliseconds 250
    }
    throw 'PresentMon não abriu a sessão ETW no prazo.'
}

function Complete-C2PresentMon($Target, $Capture, $Run, $Session, [switch]$Elevate) {
    if ($Capture -and -not $Capture.WaitForExit(12000)) {
        $stop = Start-C2PresentMon $Target $Run $Session -Elevate:$Elevate -Stop
        try { $null = $stop.WaitForExit(12000) } finally { $stop.Dispose() }
        $null = $Capture.WaitForExit(12000)
        throw 'PresentMon exigiu pedido de encerramento da sessão ETW.'
    }
    if (Test-C2Etw $Session) { throw 'Sessão ETW ainda ativa após o encerramento.' }
    if ($Capture -and $Capture.ExitCode -ne 0) { throw "PresentMon saiu com código $($Capture.ExitCode)." }
}

function Start-C2Nvml($Python, $Target, $Run, $Gpu) {
    $arguments = @('-I', '-X', 'utf8', (Join-Path $PSScriptRoot 'coletar-nvml.py'),
        '--pid', "$($Target.Id)", '--csv', (Join-Path $Run 'nvml.csv'),
        '--status', (Join-Path $Run 'nvml.status.json'), '--stop-file', (Join-Path $Run 'nvml.stop'))
    if ($Gpu) { $arguments += @('--gpu', $Gpu) }
    Start-C2Process $Python $arguments $Run 'nvml'
}

function Start-C2Pdh($Target, $Run) {
    $scriptPath = Join-Path $PSScriptRoot 'base/coletar-v2.ps1'
    if (!(Test-Path -LiteralPath $scriptPath)) {
        $scriptPath = Join-Path $PSScriptRoot '../ferramentas/coletar-v2.ps1'
    }
    Start-C2Process (Get-C2Pwsh) @('-NoProfile', '-File', $scriptPath, '-GameProcessId', "$($Target.Id)",
        '-StartupWaitSeconds', '3', '-OutCsv', (Join-Path $Run 'contadores-v2.csv')) $Run 'pdh'
}

function Complete-C2Collector($Collector, $Name) {
    if (!$Collector.WaitForExit(10000)) { throw "$Name não confirmou saída graciosa no prazo." }
    if ($Collector.ExitCode) { throw "$Name saiu com código $($Collector.ExitCode)." }
}

function Get-C2Clock {
    $before = [Diagnostics.Stopwatch]::GetTimestamp()
    $utc = [DateTime]::UtcNow.ToString('o')
    $after = [Diagnostics.Stopwatch]::GetTimestamp()
    @{ utc = $utc; qpc = $before + [long](($after - $before) / 2) }
}
