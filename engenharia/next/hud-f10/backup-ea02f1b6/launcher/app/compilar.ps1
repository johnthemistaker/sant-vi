param([switch]$Teste,[switch]$Validar)
$ErrorActionPreference='Stop'
$dir = Get-Item -LiteralPath 'C:\ReC-relatorios'
$destino = $dir.ResolveLinkTarget($true)
$orq = if ($destino) { Join-Path $destino.FullName '_work\orq' } else { Join-Path $dir.FullName '_work\orq' }
$trava = Join-Path $orq 'lock-pesado.txt'
function Confirmar-BuildDisponivel {
    if (Test-Path -LiteralPath (Join-Path $orq 'pausa-fila.txt')) { throw 'A fila está pausada.' }
    if (Get-Process -Name 'Sant Launcher',Vereda,lancador,larp,clancy,clancy-anr,vodka,leonida,'sant-vi-ng*',game_scarlett_master -ErrorAction SilentlyContinue) {
        throw 'Feche o lançador e aguarde o encerramento do runtime antes de compilar.'
    }
}

function Publicar-Release([string]$Origem, [string]$Instalado) {
    Confirmar-BuildDisponivel
    $temporario = "$Instalado.$([guid]::NewGuid().ToString('N')).tmp"
    try {
        $esperado = (Get-FileHash -LiteralPath $Origem -Algorithm SHA256).Hash
        [IO.File]::Copy($Origem, $temporario)
        if ((Get-FileHash -LiteralPath $temporario -Algorithm SHA256).Hash -cne $esperado) {
            throw 'A cópia de Sant Launcher.exe diverge do SHA-256 do build.'
        }
        Confirmar-BuildDisponivel
        [IO.File]::Move($temporario, $Instalado, $true)
        if ((Get-FileHash -LiteralPath $Instalado -Algorithm SHA256).Hash -cne $esperado) {
            throw 'O SHA-256 de Sant Launcher.exe diverge do build publicado.'
        }
        Write-Host "Publicado: $Instalado | SHA-256 $esperado"
    } finally { [IO.File]::Delete($temporario) }
}

Confirmar-BuildDisponivel
Write-Host 'Aguardando trava pesada para a compilação do lançador.'
$watch = [IO.FileSystemWatcher]::new($orq, 'lock-pesado.txt')
$watch.NotifyFilter = [IO.NotifyFilters]::FileName
$watch.EnableRaisingEvents = $true
try {
    while ($true) {
        Confirmar-BuildDisponivel
        try { $arquivo = [IO.File]::Open($trava,'CreateNew','Write','Read'); break }
        catch [IO.IOException] {
            if (!(Test-Path -LiteralPath $trava)) { continue }
            $null = $watch.WaitForChanged([IO.WatcherChangeTypes]::Deleted,1000)
        }
    }
} finally { $watch.Dispose() }
$dono = "owner=build lancador pid=$PID desde $(Get-Date -Format o)"
$processo = $null
$code = 1
try {
    try { $dados = [Text.Encoding]::UTF8.GetBytes($dono); $arquivo.Write($dados) } finally { $arquivo.Dispose() }
    Write-Host 'Trava pesada em posse de build lancador.'
    $acoes = if ($Validar) { 'build','test' } elseif ($Teste) { 'test' } else { 'build' }
    $env:CARGO_TARGET_DIR = Join-Path $PSScriptRoot 'target'
    $limite = [DateTime]::UtcNow.AddSeconds(835)
    foreach ($acao in $acoes) {
        Confirmar-BuildDisponivel
        $processo = Start-Process cargo.exe -WorkingDirectory $PSScriptRoot -ArgumentList @('+1.98.1',$acao,'--release','--offline','--locked','-j','10') -NoNewWindow -PassThru
        $null = $processo.Handle
        $restante = [int][Math]::Max(1,($limite-[DateTime]::UtcNow).TotalMilliseconds)
        if (!$processo.WaitForExit($restante)) {
            $processo.Kill($true)
            $processo.WaitForExit()
            throw 'Rodada encerrada no limite da trava. Execute outra rodada para continuar a partir do cache.'
        }
        $code = $processo.ExitCode
        if ($code -ne 0) { break }
    }
    if ($code -eq 0 -and 'build' -in $acoes) {
        $origem = Join-Path $env:CARGO_TARGET_DIR 'release\lancador.exe'
        $instalado = Join-Path (Split-Path $PSScriptRoot) 'Sant Launcher.exe'
        Publicar-Release $origem $instalado
    }
} finally {
    if ($processo -and !$processo.HasExited) { $processo.Kill($true); $processo.WaitForExit() }
    if ((Test-Path -LiteralPath $trava) -and [IO.File]::ReadAllText($trava) -ceq $dono) { [IO.File]::Delete($trava) }
    Write-Host 'Posse da trava encerrada.'
}
exit $code
