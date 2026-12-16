function Confirmar-TagLarpCity([string]$Tag, [string]$Commit) {
    $ref = "refs/tags/$Tag"
    $linhas = & git -c http.userAgent=release-inventory -c credential.helper= -c http.extraHeader= -c http.lowSpeedLimit=1 -c http.lowSpeedTime=8 ls-remote --exit-code "https://github.com/$repoLarpCity.git" $ref "$ref^{}"
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao conferir a tag oficial.' }
    $refs = @{}
    foreach ($linha in $linhas) {
        $hash, $nome = $linha -split "`t", 2
        $refs[$nome] = $hash
    }
    if (($refs["$ref^{}"] ?? $refs[$ref]) -cne $Commit) { throw 'A tag divergiu da versão confirmada.' }
}

function Expandir-BinariosLarpCity($Pacote, [string]$Pasta, [switch]$SomenteExe) {
    $nome = [string]$Pacote.nome
    $tag = [string]$Pacote.tag
    if ($tag -cnotmatch '^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$' -or
        $nome -cnotmatch '^larp-[A-Za-z0-9._-]+-windows(?:-nvidia)?-(?:FULL|UPDATE)\.zip$' -or
        $Pacote.url -cne "https://github.com/$repoLarpCity/releases/download/$tag/$nome" -or
        $Pacote.sha256 -cnotmatch '^[a-f0-9]{64}$') { throw 'Identidade de pacote oficial inválida.' }
    Confirmar-EspacoLivre $Pasta 2GB
    $zip = Join-Path $Pasta $nome
    $anterior = $ProgressPreference
    try {
        $ProgressPreference = 'SilentlyContinue'
        Invoke-WebRequest $Pacote.url -UserAgent 'release-inventory' -OutFile $zip -TimeoutSec 30
        if ((Hash-Arquivo $zip) -ine $Pacote.sha256) { throw 'O SHA-256 do ZIP diverge do publicado no GitHub.' }
        if (Test-Path -LiteralPath $pausa) { throw 'Fila pausada.' }
        Confirmar-PCDisponivel
        $compactado = [IO.Compression.ZipFile]::OpenRead($zip)
        try {
            $exes = @($compactado.Entries | Where-Object FullName -CMatch '^(?:Larp/)?bin/larp\.exe$')
            if ($exes.Count -ne 1) { throw 'O ZIP não contém um único bin/larp.exe no layout esperado.' }
            $prefixo = $exes[0].FullName -replace 'larp\.exe$', ''
            $files = @($compactado.Entries | Where-Object {
                $_.Name -and $_.FullName.StartsWith($prefixo, 'Ordinal') -and $_.Name -notmatch '\.(?:bat|cmd|ps1|lnk|url|vbs|js|reg|msi)$' -and
                (!$SomenteExe -or $_.FullName -ceq $exes[0].FullName)
            })
            Confirmar-EspacoLivre $Pasta (1GB + [long]($files | Measure-Object Length -Sum).Sum)
            $vistos = @{}
            foreach ($entry in $files) {
                $rel = $entry.FullName.Substring($prefixo.Length)
                if ($rel -cnotmatch '^[A-Za-z0-9 _()./-]+$' -or $rel -match '(?:^|/)(?:\.{1,2}|[^/]*[. ])(?:/|$)' -or
                    $rel -match '(?:^|/)(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|/|$)' -or $vistos.ContainsKey($rel)) {
                    throw "Caminho não permitido no ZIP: $rel"
                }
                $vistos[$rel] = $true
                $alvo = Join-Path (Join-Path $Pasta 'bin') $rel
                $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($alvo))
                [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $alvo, [bool]$SomenteExe)
            }
        } finally { $compactado.Dispose() }
    } finally {
        $ProgressPreference = $anterior
        [IO.File]::Delete($zip)
    }
}

function Instalar-LarpCity([string]$Tag, [string]$CommitEsperado) {
    if (Test-Path -LiteralPath $pausa) { throw 'Fila pausada.' }
    Confirmar-PCDisponivel
    $id = ('larpcity-' + $Tag).ToLowerInvariant() -replace '[^a-z0-9]+','-'
    $id = $id.TrimEnd('-')
    $root = Join-Path (Split-Path $PSScriptRoot) 'Sant-VI\forks'
    $destino = Join-Path $root ('larpcity-' + ($Tag -replace '^v(?=\d)',''))
    $staging = "$destino.partial-$([guid]::NewGuid().ToString('N'))"
    $dono = "owner=instalar-$id pid=$PID"
    $catalogoPath = Join-Path $PSScriptRoot 'versoes.json'
    $tmp = "$catalogoPath.$PID.tmp"
    $moveu = $false
    $publicou = $false
    foreach ($caminho in $destino,$staging,$catalogoPath,$tmp) { Confirmar-Caminho $caminho }
    Entrar-Trava $dono $false
    try {
        $linhas = @(Ler-Catalogo)
        if (($linhas | Where-Object id -CEQ $id) -or (Test-Path -LiteralPath $destino)) { throw 'Esta tag já está instalada ou a pasta requer revisão.' }
        if (Test-Path -LiteralPath $pausa) { throw 'Fila pausada.' }
        Confirmar-PCDisponivel
        Confirmar-EspacoLivre $destino 2GB
        $estado = Ler-EstadoConsulta
        $detalhe = $estado.detalhes["larpcity-oficial/$Tag/$CommitEsperado"]
        if (!$detalhe.pacote -or $detalhe.bloqueada) { throw 'Leia e confirme uma release oficial com ZIP verificado.' }
        $release = Ler-ReleaseLarpCity $Tag
        if (!$release.pacote -or $release.pacote.sha256 -cne $detalhe.pacote.sha256 -or
            $release.pacote.url -cne $detalhe.pacote.url -or $release.patch.sha256 -cne $detalhe.patch.sha256 -or
            $release.patch.url -cne $detalhe.patch.url) { throw 'O pacote publicado mudou após a consulta. Revise a release.' }
        Confirmar-TagLarpCity $Tag $CommitEsperado
        $commitBase = $null
        if ($release.patch) {
            $baseTag = $estado.tags[$repoLarpCity] | Where-Object { $_.Tag -ceq $release.pacote.tag } | Select-Object -First 1
            if (!$baseTag) { throw 'Consulte a tag oficial que serve de base para o ZIP de atualização.' }
            $commitBase = [string]$baseTag.commit
            Confirmar-TagLarpCity $baseTag.Tag $commitBase
        }
        $null = [IO.Directory]::CreateDirectory($staging)
        Expandir-BinariosLarpCity $release.pacote $staging
        if ($release.patch) { Expandir-BinariosLarpCity $release.patch $staging -SomenteExe }
        $docsRef = $commitBase ?? $CommitEsperado
        $docs = Invoke-WebRequest "https://raw.githubusercontent.com/$repoLarpCity/$docsRef/docs/environment-variables.md" -UserAgent 'release-inventory' -TimeoutSec 10 -SkipHttpErrorCheck
        $preload = $docs.StatusCode -eq 200 -and $docs.Content -match '(?m)^\| `LARP_PRELOAD` \|'
        $offline = $false
        $stagedExe = Join-Path $staging 'bin\larp.exe'
        Testar-CliFork $stagedExe $offline
        $exe = Join-Path $destino 'bin\larp.exe'
        $sha = Hash-Arquivo $stagedExe
        $origemDados = Split-Path $ini
        $data = Join-Path $staging 'data\7952987A'
        $null = [IO.Directory]::CreateDirectory($data)
        foreach ($nome in 'settings.ini','saves','storage') {
            $origem = Join-Path $origemDados $nome
            Confirmar-Caminho $origem
            if (Test-Path -LiteralPath $origem -PathType Container) { Confirmar-Arvore $origem }
            if (Test-Path -LiteralPath $origem) { Copy-Item -LiteralPath $origem -Destination $data -Recurse }
        }
        $dados = @(Get-ChildItem -LiteralPath $data -Force -Recurse -File | ForEach-Object {
            $rel = [IO.Path]::GetRelativePath($data, $_.FullName)
            $hash = Hash-Arquivo $_.FullName
            if ($hash -cne (Hash-Arquivo (Join-Path $origemDados $rel))) { throw "Dados copiados divergiram: $rel" }
            @{ arquivo=$rel; sha256=$hash }
        })
        if (!(Test-Path -LiteralPath (Join-Path $data 'settings.ini') -PathType Leaf)) { throw 'INI original ausente.' }
        $null = [IO.Directory]::CreateDirectory((Join-Path $staging 'cache\pipelines'))
        $bin = Join-Path $staging 'bin'
        $binarios = @(Get-ChildItem -LiteralPath $bin -Force -Recurse -File | ForEach-Object {
            @{ arquivo=[IO.Path]::GetRelativePath($bin,$_.FullName); sha256=(Hash-Arquivo $_.FullName) }
        })
        $proveniencia = Join-Path $destino 'proveniencia.json'
        $fork = @{
            repo=$repoLarpCity; tag=$Tag; origem=$detalhe.origem; instancia=$destino; binario='larp.exe'
            oficial=$true; previa=[bool]$release.previa; prefixo='LARP'; preload=$preload; preloadOffline=$offline; pipelineCacheEnv=$true
        }
        $registro = $fork + @{
            tipoOrigem='zip-release'; commit=$CommitEsperado; commitBase=$commitBase; exe=$exe; sha256=$sha
            pacotes=@($release.pacote,$release.patch | Where-Object { $_ }); binarios=$binarios; dadosIniciais=$dados
        }
        [IO.File]::WriteAllText((Join-Path $staging 'proveniencia.json'), ($registro | ConvertTo-Json -Depth 12))
        $entrada = [ordered]@{
            id=$id; nome="LarpCity oficial · $Tag"; commit=$CommitEsperado; base="$repoLarpCity · $Tag"
            descricao='LarpCity oficial com cache e dados isolados.'; estado='oficial'; data=(Get-Date -Format yyyy-MM-dd)
            estadoNota=$(if ($release.previa) { 'Pré-release oficial do GitHub.' } else { 'Release oficial do GitHub.' })
            exe=$exe; sha256=$sha; console='series-x'; streamBudget='default'; partidaLiberada=$true
            ambiente=@{ LARP_DATA_DIR=(Join-Path $destino 'data') }; LARP_CACHE_DIR=(Join-Path $destino 'cache')
            manifestoStore=(Join-Path $destino 'manifestos'); scriptCandidata=(Join-Path $PSScriptRoot 'jogar-fork.ps1')
            configCandidata=$proveniencia; forks=$fork
        }
        if (Test-Path -LiteralPath $pausa) { throw 'Fila pausada.' }
        Confirmar-PCDisponivel
        [IO.File]::WriteAllText($tmp, (ConvertTo-Json -InputObject @($linhas + $entrada) -Depth 14))
        [IO.Directory]::Move($staging, $destino)
        $moveu = $true
        [IO.File]::Replace($tmp, $catalogoPath, "$catalogoPath.antes-$id.bak")
        $publicou = $true
        Write-Host "ZIP oficial verificado e registrado: $destino"
        return $id
    } finally {
        try {
            [IO.File]::Delete($tmp)
            if (!$publicou) {
                $limpar = if ($moveu) { $destino } else { $staging }
                if ([IO.Path]::GetDirectoryName($limpar) -ieq $root -and (Test-Path -LiteralPath $limpar -PathType Container)) {
                    Confirmar-Caminho $limpar
                    Confirmar-Arvore $limpar
                    [IO.Directory]::Delete($limpar, $true)
                }
            }
        } finally { Remover-MarcadorProprio $trava $dono }
    }
}
