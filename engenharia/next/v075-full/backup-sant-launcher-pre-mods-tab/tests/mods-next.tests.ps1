#Requires -Version 7.5
param([string]$Evidencias)
$ErrorActionPreference = 'Stop'
$launcher = Split-Path $PSScriptRoot
. (Join-Path $launcher 'mods-next.ps1')

function Exigir([bool]$Condicao, [string]$Motivo) { if (!$Condicao) { throw $Motivo } }
function Exigir-Rejeicao([string]$Pasta, [string]$Mensagem) {
    $erro = ''
    try { Definir-ModsNext @{} $Pasta 'ativado' } catch { $erro = $_.Exception.Message }
    Exigir ($erro -like "$Mensagem*") "Esperava '$Mensagem', recebi '$erro'"
}

$base = [IO.Path]::GetFullPath(($env:CARGO_TARGET_DIR ?? [IO.Path]::GetTempPath()))
$id = "mods-next-test-$([guid]::NewGuid())"
$pasta = Join-Path $base $id
$plano = @{LARP_MODS_DIR='herdado'; LARP_NO_MODS='0'; LARP_NEXT_INI='1'}
Definir-ModsNext $plano $pasta
Exigir ($plano.LARP_NO_MODS -ceq '1' -and !$plano.ContainsKey('LARP_MODS_DIR')) 'Padrão incorreto'
Exigir-Rejeicao $pasta 'Pasta de Mods / Trainer não encontrada'
$null = New-Item -ItemType Directory -Path $pasta
try {
    Exigir-Rejeicao $pasta 'Nenhum arquivo .dll ou .asi'
    $null = New-Item -ItemType Directory -Path "$pasta\falso.dll"
    [IO.File]::WriteAllText("$pasta\texto.asi.txt", 'teste')
    Exigir-Rejeicao $pasta 'Nenhum arquivo .dll ou .asi'
    foreach ($ext in 'DLL','asi') {
        $file = "$pasta\teste.$ext"
        [IO.File]::WriteAllText($file, 'simulação')
        Definir-ModsNext $plano $pasta 'ativado'
        Exigir ($plano.LARP_MODS_DIR -ceq $pasta -and !$plano.ContainsKey('LARP_NO_MODS')) 'Ativação incorreta'
        Definir-ModsNext $plano $pasta 'desativado'
        Exigir ($plano.LARP_NO_MODS -ceq '1' -and !$plano.ContainsKey('LARP_MODS_DIR') -and $plano.LARP_NEXT_INI -ceq '1') 'Desativação incorreta'
        Remove-Item -LiteralPath $file
    }
} finally {
    $caminho = (Resolve-Path -LiteralPath $pasta).ProviderPath
    if ([IO.Path]::GetDirectoryName($caminho) -ine $base.TrimEnd('\') -or [IO.Path]::GetFileName($caminho) -cne $id) {
        throw 'Pasta temporária divergente.'
    }
    Remove-Item -LiteralPath $caminho -Recurse -Force
}

$next = 'C:\Sant-VI-dev\Sant-VI-Next'
$mods = "$next\mods-trainer"
$instalado = (Test-Path -LiteralPath $mods -PathType Container) -and
    [bool](Get-ChildItem -LiteralPath $mods -File -Force | Where-Object Extension -In '.asi','.dll')
$originalDir = $env:LARP_MODS_DIR
$originalNo = $env:LARP_NO_MODS
try {
    $env:LARP_MODS_DIR = 'C:\herdado'
    $env:LARP_NO_MODS = '0'
    foreach ($perfil in 'meu','70pct') {
        foreach ($modo in 'padrao','desativado','ativado') {
            $opcoes = @('-Modo','teste-seco','-PerfilSave',$perfil)
            if ($modo -ne 'padrao') { $opcoes += @('-ModoMods',$modo) }
            $saida = & pwsh -NoProfile -NonInteractive -File "$launcher\executar-procedimento.ps1" -Script "$launcher\jogar-sant-vi-next.ps1" -Config "$next\suporte\build.json" @opcoes 2>&1
            $ativo = $modo -eq 'ativado'
            if ($ativo -and !$instalado) {
                Exigir ($LASTEXITCODE -eq 1 -and ($saida -join ' ') -match 'Pasta de Mods / Trainer não encontrada|Nenhum arquivo .dll ou .asi') 'Faltou erro de instalação'
                continue
            }
            Exigir ($LASTEXITCODE -eq 0) "Falha no modo seco $perfil $modo - $saida"
            $status = if ($ativo) { "ativado (LARP_MODS_DIR=$mods)" } else { 'desativado (LARP_NO_MODS=1)' }
            Exigir ($saida -ccontains "Mods / Trainer: $status") 'Mensagem de mods incorreta'
            $texto = $saida -join [Environment]::NewLine
            $json = $texto.Substring($texto.IndexOf('{'))
            $resultado = $json | ConvertFrom-Json -AsHashtable
            $esperado = if ($ativo) { 'ativado' } else { 'desativado' }
            Exigir ($resultado.perfilSave -ceq $perfil -and $resultado.modoMods -ceq $esperado) 'Opções divergentes'
            foreach ($envio in $resultado.options,$resultado.launchOptions) {
                if ($ativo) {
                    Exigir ($envio.LARP_MODS_DIR -ceq $mods -and !$envio.Contains('LARP_NO_MODS')) 'Pasta divergente'
                } else {
                    Exigir ($envio.LARP_NO_MODS -ceq '1' -and !$envio.Contains('LARP_MODS_DIR')) 'Mods não desativados'
                }
                $dados = if ($perfil -eq '70pct') { 'data-save-70pct' } else { 'data' }
                Exigir ($envio.LARP_DATA_DIR.EndsWith("\forks\sant-vi-next\$dados") -and $envio.LARP_NEXT_INI -ceq '1') 'Dados ou INI divergentes'
            }
            if ($Evidencias) { $json | Set-Content -LiteralPath "$Evidencias\launcher-mods-$perfil-$modo.json" }
            Write-Host "OK $perfil $modo | Mods / Trainer: $status"
        }
    }
} finally {
    $env:LARP_MODS_DIR = $originalDir
    $env:LARP_NO_MODS = $originalNo
}
