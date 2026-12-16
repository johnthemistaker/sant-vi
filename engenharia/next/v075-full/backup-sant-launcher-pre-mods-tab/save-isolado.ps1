function Copiar-DadosPartidaIsolada([string]$Destino,[string]$Saves,[string]$Storage,[string]$Ini) {
    $ErrorActionPreference = 'Stop'
    Confirmar-Caminho $Destino
    if (Test-Path -LiteralPath $Destino) { throw 'A cópia de sessão precisa de uma pasta nova.' }
    foreach ($p in $Saves,$Storage) {
        Confirmar-Caminho $p
        if (!(Test-Path -LiteralPath $p -PathType Container)) { throw "Pasta de origem ausente: $p" }
        Confirmar-Arvore $p
    }
    if (!(Get-ChildItem -LiteralPath $Saves -Filter manifest -File -Recurse | Select-Object -First 1)) {
        throw 'A origem não contém um save com manifesto.'
    }
    Confirmar-Caminho $Ini
    $titulo = Join-Path $Destino '7952987A'
    [void][IO.Directory]::CreateDirectory($titulo)
    foreach ($origem in $Saves,$Storage,$Ini) {
        $copia = Join-Path $titulo (Split-Path $origem -Leaf)
        Copy-Item -LiteralPath $origem -Destination $copia -Recurse -ErrorAction Stop
        if ([IO.Directory]::Exists($copia)) {
            Confirmar-Arvore $copia
            foreach ($f in Get-ChildItem -LiteralPath $origem -Recurse -File -Force) {
                $alvo = Join-Path $copia ([IO.Path]::GetRelativePath($origem,$f.FullName))
                if ((Hash-Arquivo $alvo) -ne (Hash-Arquivo $f.FullName)) { throw 'A cópia do save ou da galeria divergiu.' }
            }
        } elseif ((Hash-Arquivo $origem) -ne (Hash-Arquivo $copia)) { throw 'Configuração divergente na cópia.' }
    }
    Write-Host "Cópia privada preparada: $Destino"
}
