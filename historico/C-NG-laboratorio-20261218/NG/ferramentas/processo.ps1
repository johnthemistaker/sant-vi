function Find-TargetProcess {
    param([string]$ProcessName, [int]$GameProcessId)
    if ($GameProcessId) { return Get-Process -Id $GameProcessId -ErrorAction SilentlyContinue }
    $session = [Diagnostics.Process]::GetCurrentProcess().SessionId
    if ($ProcessName) {
        return Get-Process -Name $ProcessName -ErrorAction SilentlyContinue |
            Where-Object SessionId -eq $session |
            Sort-Object StartTime -Descending | Select-Object -First 1
    }
    $filter = "SessionId=$session AND (Name='leonida.exe' OR Name='leonida_sm.exe')"
    $candidates = Get-CimInstance Win32_Process -Filter $filter |
        Where-Object { $_.CommandLine -match '(?i)^\s*(?:"[^"]+"|\S+)\s+"?run"?\s+"?(?:[^"]*\\)?game_scarlett_master\.exe"?(?=\s|$).*\s"?--execute"?(?=\s|$)' } |
        Sort-Object CreationDate -Descending
    foreach ($candidate in $candidates) {
        $target = Get-Process -Id $candidate.ProcessId -ErrorAction SilentlyContinue
        if (-not $target) { continue }
        try {
            $mapped = $target.Modules | Where-Object ModuleName -match '^leonida-image-[0-9a-f]{16}\.dll$' |
                Select-Object -First 1
            if ($mapped) { return $target }
        } catch {
            Write-Verbose "Processo $($candidate.ProcessId) ainda sem acesso aos módulos: $_"
        }
        $target.Dispose()
    }
}
