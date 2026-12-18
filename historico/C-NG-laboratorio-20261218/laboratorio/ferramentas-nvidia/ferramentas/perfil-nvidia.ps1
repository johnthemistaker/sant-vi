# Perfil NVIDIA de teste da CNF: ver, aplicar e restaurar. Usa ferramentas\nvdrs.py (NVAPI do próprio driver).
#   -Acao ver        só leitura: em que perfil larp.exe, leonida.exe etc. estão e o valor de 0x001ABC0F.
#   -Acao aplicar    pede administrador (UAC): grava uma cópia do banco de perfis em perfil-nvidia\ e cria o perfil
#                    "CNF teste - shader heap 1 GiB" só com larp.exe e 0x001ABC0F = 0x40000000 (1 GiB).
#                    Não mexe no perfil global, em perfis existentes, em leonida.exe (Sant-VI) nem em victory.exe.
#   -Acao restaurar  pede administrador (UAC): apaga só esse perfil, depois de conferir que é o mesmo que foi criado.
# Cada ação deixa o que fez em perfil-nvidia\perfil-nvidia.log; o registro do perfil fica em
# perfil-nvidia\registro-heap1g.json.
param([Parameter(Mandatory)][ValidateSet('ver', 'aplicar', 'restaurar')][string]$Acao, [switch]$Elevado)
$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
$dir = Join-Path $raiz 'perfil-nvidia'
$nvdrs = Join-Path $PSScriptRoot 'nvdrs.py'
$registro = Join-Path $dir 'registro-heap1g.json'
$log = Join-Path $dir 'perfil-nvidia.log'
$python = (Get-Command python.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source

$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if ($Acao -ne 'ver' -and -not $admin) {
    if ($Elevado) { Write-Host 'A elevação não deu administrador; nada foi feito.' -ForegroundColor Yellow; exit 1 }
    Write-Host "O Windows vai pedir permissão (UAC) para $Acao o perfil NVIDIA de teste." -ForegroundColor Yellow
    $p = Start-Process powershell -Verb RunAs -Wait -PassThru -ArgumentList @(
        '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`"", '-Acao', $Acao, '-Elevado')
    if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log -Tail 40 -Encoding UTF8 }
    exit $p.ExitCode
}

function Write-Log([string[]]$Linhas) {
    Add-Content -LiteralPath $log -Encoding UTF8 -Value $Linhas
    $Linhas | ForEach-Object { Write-Host $_ }
}

$codigo = 0
try {
    Write-Log @('', "=== $(Get-Date -Format o) | $Acao | usuário $env:USERNAME | administrador: $admin")
    switch ($Acao) {
        'ver' {
            $tmp = Join-Path $env:TEMP "cnf-perfil-ver.json"
            & $python -I -X utf8 $nvdrs inspecionar --json $tmp | Out-Null
            $e = Get-Content -LiteralPath $tmp -Raw -Encoding UTF8 | ConvertFrom-Json
            Write-Log "driver $($e.driver) ($($e.ramo)); perfis no banco: $($e.perfis_no_banco)"
            foreach ($n in $e.executaveis.PSObject.Properties) {
                $v = $n.Value
                $t = if ($v -is [string]) { $v } else { "perfil '$($v.perfil)'$(if ($v.perfil_predefinido) { ' (predefinido da NVIDIA)' }), 0x001ABC0F=$(if ($v.opcao_0x001ABC0F) { $v.opcao_0x001ABC0F.valor } else { 'padrão do driver' })" }
                Write-Log "  $($n.Name): $t"
            }
            Remove-Item -LiteralPath $tmp -ErrorAction SilentlyContinue
        }
        'aplicar' {
            $backup = Join-Path $dir ("backup-drs-antes-de-aplicar-{0}.nvdrs" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
            $o = & $python -I -X utf8 $nvdrs exportar --saida $backup 2>&1
            Write-Log ($o | ForEach-Object { "$_" })
            if ($LASTEXITCODE -ne 0) { throw 'a cópia do banco de perfis falhou; nada foi aplicado' }
            $o = & $python -I -X utf8 $nvdrs aplicar --registro $registro 2>&1
            Write-Log ($o | ForEach-Object { "$_" })
            if ($LASTEXITCODE -ne 0) { throw 'aplicar falhou (veja acima); conferido antes de salvar' }
        }
        'restaurar' {
            if (-not (Test-Path -LiteralPath $registro)) { throw "sem registro em ${registro}: nada a restaurar" }
            $o = & $python -I -X utf8 $nvdrs restaurar --registro $registro 2>&1
            Write-Log ($o | ForEach-Object { "$_" })
            if ($LASTEXITCODE -ne 0) { throw 'restaurar falhou (veja acima)' }
            $arquivo = Join-Path $dir ("registro-heap1g-restaurado-{0}.json" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
            Move-Item -LiteralPath $registro -Destination $arquivo
            Write-Log "registro arquivado em $arquivo"
        }
    }
} catch {
    Write-Log "FALHOU: $($_.Exception.Message)"
    $codigo = 1
}
if ($Elevado) { Write-Host ''; Read-Host 'Enter para fechar' | Out-Null }
exit $codigo
