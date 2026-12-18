# Build release do larp a partir de um worktree local (branches local/*), com target dir próprio, pela fila:
# espera a trava livre, sem pausa do João e sem larp aberto; segura a trava durante o cargo.
# Depois copia o bin oficial da instância para <Instancia>\bin-<Rotulo> e troca só o larp.exe.
param(
    [Parameter(Mandatory)] [string]$Rotulo,
    [Parameter(Mandatory)] [string]$Worktree,
    [string]$Features = '',
    [string]$Instancia = 'C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste',
    [int]$EsperaMaxMin = 240,
    # Target dir a reaproveitar (dependências já compiladas); padrão = o próprio rótulo.
    [string]$Alvo = '',
    # Perfil do cargo: release (padrão), diag ou tracy (com -Features tracy).
    [string]$Perfil = 'release'
)
$ErrorActionPreference = 'Stop'
$orq = 'C:\ReC-relatorios\_work\orq'; $trava = Join-Path $orq 'lock-pesado.txt'; $pausa = Join-Path $orq 'pausa-fila.txt'
$tgt = "C:\Users\joaop\Projetos\CNF-v1.2.3-agua\build\target-$(if ($Alvo) { $Alvo } else { $Rotulo })"
$log = "C:\Users\joaop\Projetos\CNF-v1.2.3-agua\build\build-$Rotulo-$(Get-Date -Format yyyyMMdd-HHmmss).log"
New-Item -ItemType Directory -Force (Split-Path $log) | Out-Null
$t0 = Get-Date
while ($true) {
    if (!(Test-Path $pausa) -and !(Test-Path $trava) -and !(Get-Process larp -ErrorAction SilentlyContinue)) {
        try {
            $s = [IO.File]::Open($trava, 'CreateNew', 'Write', 'Read'); $w = [IO.StreamWriter]::new($s)
            try { $w.WriteLine("build $Rotulo pid=$PID desde $(Get-Date -Format o)") } finally { $w.Dispose() }
            break
        } catch [IO.IOException] { }
    }
    if (((Get-Date) - $t0).TotalMinutes -gt $EsperaMaxMin) { throw 'fila ocupada demais' }
    Start-Sleep -Seconds 5
}
try {
    $env:LARP_DXC_JOBS = '4'
    $t1 = Get-Date
    Push-Location $Worktree
    "worktree $Worktree @ $(git rev-parse HEAD) features='$Features'" | Tee-Object -FilePath $log
    $feat = if ($Features) { @('--features', $Features) } else { @() }
    & cargo build --locked --profile $Perfil -p larp @feat --target-dir $tgt -j 10 *>&1 | Tee-Object -FilePath $log -Append | Select-Object -Last 5
    $rc = $LASTEXITCODE
    Pop-Location
    "rc=$rc s=$([math]::Round(((Get-Date)-$t1).TotalSeconds))" | Tee-Object -FilePath $log -Append
    if ($rc -ne 0) { throw "cargo build falhou (rc=$rc)" }
    $bin = Join-Path $Instancia "bin-$Rotulo"
    if (!(Test-Path $bin)) {
        $null = robocopy (Join-Path $Instancia 'bin') $bin /E /COPY:DAT /DCOPY:T /R:1 /W:1 /NFL /NDL /NJH /NJS /NP
        if ($LASTEXITCODE -ge 8) { throw "robocopy do bin: $LASTEXITCODE" }
    }
    Copy-Item -LiteralPath "$tgt\$Perfil\larp.exe" -Destination (Join-Path $bin 'larp.exe') -Force
    # O PDB vai junto para o amostrador de CPU (LARP_SAMPLER) dar nome às funções do larp.
    if (Test-Path "$tgt\$Perfil\larp.pdb") { Copy-Item -LiteralPath "$tgt\$Perfil\larp.pdb" -Destination (Join-Path $bin 'larp.pdb') -Force }
    "larp.exe em $bin : $((Get-FileHash (Join-Path $bin 'larp.exe')).Hash)" | Tee-Object -FilePath $log -Append
} finally {
    if ((Test-Path $trava) -and ((Get-Content $trava -Raw) -match "pid=$PID ")) { Remove-Item -LiteralPath $trava }
}
