@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Atualizar Sant Launcher
set "SANT_UPDATER=%~f0"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -NonInteractive -Command "$body = [IO.File]::ReadAllText($env:SANT_UPDATER) -split '(?m)^# POWERSHELL\r?$',2; & ([scriptblock]::Create($body[1]))"
if errorlevel 1 (
    echo Nao foi possivel concluir a atualizacao. Confira a mensagem acima.
    pause
    exit /b 1
)
exit /b 0

# POWERSHELL
$ErrorActionPreference = 'Stop'
$root = Split-Path -LiteralPath $env:SANT_UPDATER
$live = Join-Path $root 'Sant Launcher.exe'
$next = Join-Path $root 'Sant Launcher.new.exe'
$backup = Join-Path $root ('Sant Launcher.anterior-' + [guid]::NewGuid().ToString('N') + '.bak')
$expected = 'FE618C7BA94485F863BED826EFFAC6D3DE7C37A967F0C6FF0345B4D5EE0D5225'
function Confirm-SantPackage([string]$path) {
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $expected) {
        throw 'O arquivo recebido nao corresponde ao pacote verificado.'
    }
}
if (![IO.File]::Exists($live) -or ![IO.File]::Exists($next)) {
    throw 'Mantenha o atualizador junto dos dois executaveis. A atualizacao ja pode ter sido aplicada.'
}
Confirm-SantPackage $next
Write-Host 'Feche o Sant Launcher para continuar. Aguardando o encerramento...'
while ($true) {
    $running = @(Get-Process -Name 'Sant Launcher' -ErrorAction SilentlyContinue | Where-Object { !$_.Path -or $_.Path -eq $live })
    if (!$running.Count) { break }
    Start-Sleep -Milliseconds 500
}
Confirm-SantPackage $next
Write-Host 'Instalando com copia de seguranca...'
[IO.File]::Replace($next, $live, $backup)
try {
    Confirm-SantPackage $live
    Start-Process -FilePath $live -WorkingDirectory $root -ErrorAction Stop
} catch {
    [IO.File]::Replace($backup, $live, $next)
    throw "Versao anterior restaurada. $($_.Exception.Message)"
}
Write-Host "Sant Launcher atualizado. Backup em $backup"
