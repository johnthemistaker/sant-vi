# Os arquivos GA ficam ao lado de settings e dados de nuvem. Sincronize somente as imagens.
# Os chamadores executam esta operação sob a trava de partida do Sant Launcher.
function Sincronizar-Galeria([string]$Lancador = $PSScriptRoot) {
    $ErrorActionPreference = 'Stop'
    $catalogo = Get-Content -LiteralPath (Join-Path $Lancador 'versoes.json') -Raw | ConvertFrom-Json
    $pastas = @($catalogo | ForEach-Object {
        Join-Path $_.ambiente.LARP_DATA_DIR '7952987A/storage'
    })
    $uniforme = Join-Path $Lancador 'fg/fg-uniforme/data/7952987A'
    if (Test-Path -LiteralPath $uniforme -PathType Container) { $pastas += Join-Path $uniforme 'storage' }
    $pastas = @($pastas | ForEach-Object { [IO.Path]::GetFullPath($_) } | Sort-Object -Unique)
    $indice = Join-Path $Lancador 'galeria-compartilhada.json'
    $antes = if ([IO.File]::Exists($indice)) {
        Get-Content -LiteralPath $indice -Raw | ConvertFrom-Json -AsHashtable
    } else { @{ pastas=@(); fotos=@{} } }

    # O catálogo define os participantes. Uma entrada só do índice antigo
    # saiu da galeria. Uma pasta ativa ausente pode estar indisponível.
    $pastas = @(foreach ($pasta in $pastas) {
        if ([IO.Directory]::Exists($pasta)) { $pasta }
        elseif ($pasta -in $antes.pastas) { throw "Galeria ativa ausente: $pasta" }
    })
    if (!$pastas.Count) { return }

    $arquivos = @{}
    $nomes = @{}
    foreach ($nome in $antes.fotos.Keys) {
        if ($nome -cnotmatch '^GA(?:411|811)_\d+$') { throw "Nome inesperado no índice da galeria: $nome" }
        $nomes[$nome] = $true
    }
    foreach ($pasta in $pastas) {
        for ($dir=$pasta; $dir; $dir=[IO.Path]::GetDirectoryName($dir)) {
            $item = Get-Item -LiteralPath $dir -Force -ErrorAction SilentlyContinue
            if ($item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "Pasta da galeria redirecionada: $dir" }
        }
        $arquivos[$pasta] = @{}
        foreach ($foto in Get-ChildItem -LiteralPath $pasta -File -Force | Where-Object Name -CMatch '^GA(?:411|811)_\d+$') {
            if ($foto.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Arquivo de galeria redirecionado: $($foto.FullName)" }
            $arquivos[$pasta][$foto.Name] = (Get-FileHash -LiteralPath $foto.FullName).Hash
            $nomes[$foto.Name] = $true
        }
    }

    $fotos = @{}
    $mudancas = @()
    foreach ($nome in $nomes.Keys) {
        $anterior = $antes.fotos[$nome]
        $versoes = @{}
        foreach ($pasta in $pastas) {
            $hash = $arquivos[$pasta][$nome]
            if ($hash -eq $anterior) { continue }
            if ($hash) { $versoes[$hash] = Join-Path $pasta $nome }
            elseif ($pasta -in $antes.pastas) { $versoes['removida'] = $null }
        }
        if ($versoes.Count -gt 1) { throw "Alterações incompatíveis em $nome. As cópias foram preservadas." }
        $final = if ($versoes.Count) { @($versoes.Keys)[0] } else { $anterior }
        if ($final -eq 'removida') { $final = $null }
        if ($final) { $fotos[$nome] = $final }
        $origem = $pastas | Where-Object { $arquivos[$_][$nome] -eq $final } | Select-Object -First 1
        if ($final -and !$origem) { continue }
        foreach ($pasta in $pastas) {
            if ($arquivos[$pasta][$nome] -eq $final) { continue }
            $mudancas += @{ alvo=(Join-Path $pasta $nome); origem=$(if ($final) { Join-Path $origem $nome }); hash=$final }
        }
    }
    foreach ($m in $mudancas) {
        if (!$m.hash) { [IO.File]::Delete($m.alvo); continue }
        $tmp = "$($m.alvo).$([guid]::NewGuid()).tmp"
        try {
            [IO.File]::Copy($m.origem,$tmp)
            if ((Get-FileHash -LiteralPath $tmp).Hash -ne $m.hash) { throw "A imagem mudou durante a sincronização: $($m.origem)" }
            [IO.File]::Move($tmp,$m.alvo,$true)
        } finally { [IO.File]::Delete($tmp) }
    }
    $tempIndice = "$indice.$([guid]::NewGuid()).tmp"
    try {
        [IO.File]::WriteAllText($tempIndice, (@{pastas=$pastas; fotos=$fotos} | ConvertTo-Json -Depth 4))
        [IO.File]::Move($tempIndice,$indice,$true)
    } finally { [IO.File]::Delete($tempIndice) }
}
