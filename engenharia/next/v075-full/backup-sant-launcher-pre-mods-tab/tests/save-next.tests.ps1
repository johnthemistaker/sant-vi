#Requires -Version 7.5
$ErrorActionPreference = 'Stop'
$launcher = Split-Path $PSScriptRoot
. (Join-Path $launcher 'procedimento.ps1')
. (Join-Path $launcher 'save-next.ps1')
$real = Join-Path (Split-Path $launcher) 'Sant-VI'
$instReal = Join-Path $real 'forks\sant-vi-next'
$origemIni = Join-Path $instReal 'data\7952987A\settings.ini'
$cacheNext = 'C:\Sant-VI-dev\Sant-VI-Next\partida\cache'
$cfg = 'C:\Sant-VI-dev\Sant-VI-Next\suporte\build.json'

function Exigir([bool]$Valor, [string]$Motivo) { if (!$Valor) { throw $Motivo } }
function Inventario-Pessoal {
    # Ler diretamente a origem, sem percorrer nem modificar a junção do launcher.
    $itens = @(Get-ChildItem -LiteralPath $saveComum -Recurse -File -Force | Sort-Object FullName | ForEach-Object {
        $_.FullName + '|' + $_.LastWriteTimeUtc.Ticks + '|' + (Hash-Arquivo $_.FullName)
    })
    Exigir ($itens.Count -gt 0) 'Inventário pessoal vazio'
    Hash-Texto (($itens -join '|') + (Hash-Arquivo $origemIni) + (Hash-Arquivo "$launcher\galeria-compartilhada.json"))
}

function Testar-Plano([string]$Perfil, [string[]]$Opcoes) {
    $saida = & pwsh -NoProfile -NonInteractive -File "$launcher\executar-procedimento.ps1" -Script "$launcher\jogar-sant-vi-next.ps1" -Config $cfg @Opcoes
    Exigir ($LASTEXITCODE -eq 0) "Falha no modo seco $Perfil"
    $isolado = $Perfil -eq '70pct'
    $nome = if ($isolado) { '70% (isolado)' } else { 'Meu save' }
    Exigir ($saida -contains "Perfil de save: $nome") 'Perfil ausente em stdout'
    $json = ($saida -join [Environment]::NewLine)
    $plano = $json.Substring($json.IndexOf('{')) | ConvertFrom-Json
    $dados = if ($isolado) { "$instReal\data-save-70pct" } else { "$instReal\data" }
    $slots = if ($isolado) { "$dados\7952987A\saves" } else { $saveComum }
    Exigir ($plano.perfilSave -eq $Perfil -and $plano.save -eq $slots) 'Save divergente'
    Exigir ($plano.settings -eq "$dados\7952987A\settings.ini" -and $plano.galeria -eq "$dados\7952987A\storage") 'INI ou galeria divergente'
    foreach ($envPlano in $plano.options, $plano.launchOptions) {
        Exigir ($envPlano.LARP_DATA_DIR -eq $dados -and $envPlano.LARP_CACHE_DIR -eq $cacheNext) 'Dados ou cache divergentes'
        Exigir ($envPlano.LARP_NEXT_INI -eq '1') 'Leitura do INI desativada'
    }
    Write-Host "OK $Opcoes | $dados | $cacheNext"
    return $plano
}

$antes = Inventario-Pessoal
$padrao = Testar-Plano 'meu' @('-Seco')
$meu = Testar-Plano 'meu' @('-Modo','teste-seco','-PerfilSave','meu')
$teste = Testar-Plano '70pct' @('-Modo','teste-seco','-PerfilSave','70pct')
$null = Testar-Plano '70pct' @('-PerfilSave','70pct','-Seco')
Exigir (($padrao.play -join '|') -ceq ($meu.play -join '|') -and ($meu.play -join '|') -ceq ($teste.play -join '|')) 'Argumentos divergentes'
foreach ($key in $meu.options.psobject.Properties.Name) {
    if ($key -ne 'LARP_DATA_DIR') { Exigir ($meu.options.$key -ceq $teste.options.$key) "Mudou $key" }
}
Exigir ((Inventario-Pessoal) -ceq $antes) 'Save pessoal, configurações ou galeria foram alterados'
Write-Host "Inventário pessoal preservado · $antes"

# Todas as operações de escrita abaixo usam uma instância descartável.
$base = [IO.Path]::GetFullPath(($env:CARGO_TARGET_DIR ?? [IO.Path]::GetTempPath()))
$id = 'save-next-test-' + [guid]::NewGuid().ToString('N')
$raizTeste = Join-Path $base $id
$null = New-Item -ItemType Directory -Path $raizTeste
try {
    $instTeste = Join-Path $raizTeste 'forks\sant-vi-next'
    $t = Join-Path $instTeste 'data-save-70pct\7952987A'
    $pessoal = Join-Path $instTeste 'data\7952987A'
    $null = [IO.Directory]::CreateDirectory("$pessoal\saves")
    [IO.File]::WriteAllText("$pessoal\saves\sentinela", 'intacto')
    [IO.File]::Copy($origemIni, "$pessoal\settings.ini")
    $rel = 'laboratorio\Larp-agua\data-modelo-70pct'
    $null = [IO.Directory]::CreateDirectory("$raizTeste\$rel")
    Copy-Item -LiteralPath "$real\$rel\7952987A" -Destination "$raizTeste\$rel" -Recurse
    Preparar-Save70 $raizTeste -Simular
    Exigir (!(Test-Path $t)) 'Simulação criou arquivos'
    $null = [IO.Directory]::CreateDirectory("$t\saves")
    Preparar-Save70 $raizTeste
    Confirmar-Modelo70 $t
    Exigir ((Hash-Arquivo "$t\settings.ini") -ceq (Hash-Arquivo $origemIni)) 'INI divergente'
    [IO.File]::WriteAllText("$t\saves\progresso", 'teste')
    [IO.File]::WriteAllText("$pessoal\settings.ini", 'novo-ini')
    [IO.Directory]::Move("$t\storage", "$raizTeste\storage-anterior")
    Preparar-Save70 $raizTeste
    Exigir (([IO.File]::ReadAllText("$t\settings.ini") -ceq 'novo-ini') -and (Test-Path "$t\saves\progresso") -and
        (Test-Path "$t\storage\settings\settings.xml")) 'Falha na sincronização ou progresso perdido'
    Preparar-Save70 $raizTeste -Restaurar
    Confirmar-Modelo70 $t
    Exigir ([bool](Get-ChildItem "$instTeste\anterior-70pct-*\7952987A\saves\progresso")) 'Cópia anterior não preservada'
    $alvo = "$t\saves\redirecionado"
    $null = New-Item -ItemType Junction -Path $alvo -Target "$pessoal\saves"
    try {
        $negado = $false
        try { Preparar-Save70 $raizTeste -Restaurar } catch { $negado = $_.Exception.Message -like 'Link proibido*' }
        Exigir $negado 'Junção de teste aceita'
    } finally { [IO.Directory]::Delete($alvo) }
    $null = New-Item -ItemType HardLink -Path $alvo -Target "$pessoal\saves\sentinela"
    try {
        $negado = $false
        try { Preparar-Save70 $raizTeste } catch { $negado = $_.Exception.Message -like 'Link proibido*' }
        Exigir $negado 'Hard link de teste aceito'
    } finally { [IO.File]::Delete($alvo) }
    [IO.File]::WriteAllText("$raizTeste\$rel\7952987A\saves\extra", 'modelo-invalido')
    $negado = $false
    try { Preparar-Save70 $raizTeste -Restaurar } catch { $negado = $_.Exception.Message -like 'Modelo de 70% indisponível*' }
    Exigir $negado 'Modelo alterado aceito'
    Confirmar-Modelo70 $t
    $null = [IO.Directory]::CreateDirectory("$raizTeste\saves")
    Copy-Item -LiteralPath "$real\saves\7952987A - 70 percent.zip" -Destination "$raizTeste\saves"
    Preparar-Save70 $raizTeste -Restaurar
    Confirmar-Modelo70 $t
    Exigir ([IO.File]::ReadAllText("$pessoal\saves\sentinela") -ceq 'intacto') 'Sentinela de teste alterada'
    Write-Host 'OK preparação, INI, progresso, galeria, restauração, links, modelo inválido e ZIP'
} finally {
    $resolvido = (Resolve-Path -LiteralPath $raizTeste).ProviderPath
    if ([IO.Path]::GetDirectoryName($resolvido) -ine $base.TrimEnd('\') -or [IO.Path]::GetFileName($resolvido) -cne $id) {
        throw 'Pasta temporária inesperada'
    }
    Confirmar-Arvore70 $resolvido
    [IO.Directory]::Delete($resolvido, $true)
}
