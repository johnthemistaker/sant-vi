# Chamado por jogar-sant-vi-next.ps1 sob a trava de partida, exceto na simulação.
# Nunca vincular os dados de teste aos dados do catálogo.
function Confirmar-Arvore70([string]$Pasta) {
    Confirmar-Caminho $Pasta
    if (![IO.Directory]::Exists($Pasta)) { throw "Pasta ausente: $Pasta" }
    foreach ($item in Get-ChildItem -LiteralPath $Pasta -Recurse -Force -ErrorAction Stop) {
        if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $item.LinkType -eq 'HardLink') {
            throw "Link proibido nos dados de teste: $($item.FullName)"
        }
    }
}

function Confirmar-Modelo70([string]$Titulo) {
    $pastas = @((Join-Path $Titulo 'saves'), (Join-Path $Titulo 'storage'))
    foreach ($pasta in $pastas) { Confirmar-Arvore70 $pasta }
    # Inventário verificado dos 16 arquivos do modelo e do ZIP, inclusive Player e SARC0000.
    [string[]]$itens = @(Get-ChildItem -LiteralPath $pastas -Recurse -Force -File | ForEach-Object {
        [IO.Path]::GetRelativePath($Titulo, $_.FullName) + ' ' + (Hash-Arquivo $_.FullName)
    })
    [Array]::Sort($itens, [StringComparer]::Ordinal)
    if ((Hash-Texto ($itens -join '|')) -cne '9491E2BC865FA65F6C2A982CFF01B4C7B71338395D27AA659DA41071A8B4FDC8') {
        throw 'O conteúdo do modelo de 70% diverge do original verificado.'
    }
}

function Obter-Modelo70([string]$Sant) {
    $modelo = Join-Path $Sant 'laboratorio\Larp-agua\data-modelo-70pct\7952987A'
    try {
        Confirmar-Modelo70 $modelo
        return $modelo
    } catch {
        $zip = Join-Path $Sant 'saves\7952987A - 70 percent.zip'
        Confirmar-Caminho $zip
        if (![IO.File]::Exists($zip) -or (Hash-Arquivo $zip) -cne '994DF92EA4A74606FE85AA39B158C974FFF0852ABBA981B2A8E5E96EF80D7169') {
            throw "Modelo de 70% indisponível e ZIP ausente ou divergente. $($_.Exception.Message)"
        }
        return $zip
    }
}

function Copiar-Modelo70([string]$Origem, [string]$Titulo) {
    if ([IO.Directory]::Exists($Origem)) {
        foreach ($nome in 'saves','storage') {
            Copy-Item -LiteralPath (Join-Path $Origem $nome) -Destination $Titulo -Recurse -Force
        }
    } else {
        $zip = [IO.Compression.ZipFile]::OpenRead($Origem)
        try {
            foreach ($entry in $zip.Entries) {
                if ($entry.FullName -cnotmatch '^7952987A/((?:saves|storage)/[a-zA-Z0-9_~./-]*)$') { continue }
                $alvo = [IO.Path]::GetFullPath((Join-Path $Titulo $Matches[1]))
                if (!$alvo.StartsWith("$Titulo\", [StringComparison]::OrdinalIgnoreCase)) { throw 'Destino inválido no ZIP.' }
                if (!$entry.Name) { $null = [IO.Directory]::CreateDirectory($alvo); continue }
                $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($alvo))
                [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $alvo, $false)
            }
        } finally { $zip.Dispose() }
    }
    Confirmar-Modelo70 $Titulo
}

function Preparar-Save70([string]$Sant, [switch]$Restaurar, [switch]$Simular) {
    $inst = Join-Path $Sant 'forks\sant-vi-next'
    $iniBase = Join-Path $inst 'data\7952987A\settings.ini'
    $destino = Join-Path $inst 'data-save-70pct'
    $titulo = Join-Path $destino '7952987A'
    $saves = Join-Path $titulo 'saves'
    $galeria = Join-Path $titulo 'storage'
    Confirmar-Caminho $iniBase
    $hashIni = Hash-Arquivo $iniBase
    Confirmar-Caminho $destino
    if (Test-Path -LiteralPath $destino) { Confirmar-Arvore70 $destino }
    $novo = $Restaurar -or ![IO.Directory]::Exists($saves) -or !(Get-ChildItem -LiteralPath $saves -Force | Select-Object -First 1)
    $faltaGaleria = ![IO.Directory]::Exists($galeria)
    if ($novo -or $faltaGaleria) { $origem = Obter-Modelo70 $Sant }
    if ($Simular) { return }

    $id = [guid]::NewGuid().ToString('N')
    $stage = Join-Path $inst ".preparando-70pct-$id"
    $anterior = Join-Path $inst "anterior-70pct-$id"
    $temporario = Join-Path $inst ".settings-70pct-$id.tmp"
    $stageCriado = $false
    try {
        if ($novo -or $faltaGaleria) {
            $copia = Join-Path $stage '7952987A'
            $null = New-Item -ItemType Directory -Path $stage
            $stageCriado = $true
            $null = [IO.Directory]::CreateDirectory($copia)
            Copiar-Modelo70 $origem $copia
        }
        [IO.File]::Copy($iniBase, $temporario)
        if ((Hash-Arquivo $temporario) -cne $hashIni) { throw 'O INI mudou durante a cópia.' }
        if ($novo) {
            [IO.File]::Move($temporario, (Join-Path $copia 'settings.ini'))
            # Nunca remover a árvore anterior. Mesmo após interrupção, ela permanece recuperável.
            if ([IO.Directory]::Exists($destino)) {
                [IO.Directory]::Move($destino, $anterior)
                Write-Host "Dados de teste anteriores arquivados em $anterior"
            }
            try { [IO.Directory]::Move($stage, $destino) }
            catch {
                if ([IO.Directory]::Exists($anterior) -and ![IO.Directory]::Exists($destino)) {
                    [IO.Directory]::Move($anterior, $destino)
                }
                throw
            }
        } else {
            if ($faltaGaleria) { [IO.Directory]::Move((Join-Path $copia 'storage'), $galeria) }
            [IO.File]::Move($temporario, (Join-Path $titulo 'settings.ini'), $true)
        }
        Confirmar-Arvore70 $destino
        if ((Hash-Arquivo (Join-Path $titulo 'settings.ini')) -cne $hashIni) { throw 'INI isolado divergente.' }
    } finally {
        [IO.File]::Delete($temporario)
        if ($stageCriado -and [IO.Directory]::Exists($stage) -and [IO.Path]::GetDirectoryName($stage) -eq $inst -and
            [IO.Path]::GetFileName($stage) -ceq ".preparando-70pct-$id") {
            Confirmar-Arvore70 $stage
            [IO.Directory]::Delete($stage, $true)
        }
    }
}
