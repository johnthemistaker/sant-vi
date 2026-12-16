#Requires -Version 7.5
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9][A-Za-z0-9_.-]*$')][string]$Repo,
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]*$')][string]$Tag,
    [string]$DiretorioTrabalho,
    [ValidatePattern('^[1-9][0-9]{2,4}x[1-9][0-9]{2,4}$')][string[]]$ResolucoesPorEnv,
    [ValidatePattern('^[1-9][0-9]{2,4}x[1-9][0-9]{2,4}$')][string]$ResolucaoPadrao = '1920x1080',
    [ValidatePattern('^[a-z0-9-]+$')][string]$AtualizarDe,
    [ValidatePattern('^[a-f0-9]{40}$')][string]$CommitEsperado,
    [ValidateSet('compatível','frio','reaquecer','isolado')][string]$CacheConfirmado,
    [switch]$EscolhaManual,
    [switch]$SemMigrar
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'procedimento.ps1')
. (Join-Path $PSScriptRoot 'fork-compatibilidade.ps1')
. (Join-Path $PSScriptRoot 'consulta-forks.ps1')
if (!$DiretorioTrabalho) { $DiretorioTrabalho = Join-Path $baseRelatorios '_work\forks' }

function Invoke-GitFork {
    & git -c http.userAgent=release-inventory -c credential.helper= -c http.extraHeader= -c http.lowSpeedLimit=1 -c http.lowSpeedTime=8 @args
    if ($LASTEXITCODE -ne 0) { throw "Git falhou com código $LASTEXITCODE." }
}

# Compila o porte em fonte separada para manter o executável oficial e sua procedência.
function Preparar-VarianteAnr($Registro, [string]$Fonte, [string]$PastaBin) {
    $patch = Join-Path $PSScriptRoot 'fg\clancy-anr.patch'
    $dll = Join-Path $PSScriptRoot 'sdk\apex\FG-V.B20\dlssg\nvngx_dlssg.dll'
    Confirmar-Caminho $dll
    $dllSha = Hash-Arquivo $dll
    if ($dllSha -cne '94DC4F10B20D8034D9C1342385A545C60A92DE9B6DDEA86FD0012C7883A6E0A4') {
        throw 'O porte precisa da DLL Apex FG-V.B20 verificada.'
    }
    $area = [IO.Path]::GetFullPath($DiretorioTrabalho)
    $copia = Join-Path $area ("anr-build-" + [guid]::NewGuid().ToString('N'))
    $targetAnr = Join-Path $area 'target-clancy-anr'
    $binAnr = Join-Path $PastaBin 'clancy-anr.exe'
    foreach ($path in $patch,$copia,$targetAnr,$binAnr) { Confirmar-Caminho $path }
    $envAnterior = @{}
    foreach ($key in 'RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','CARGO_TARGET_DIR') {
        $envAnterior[$key] = [Environment]::GetEnvironmentVariable($key,'Process')
    }
    try {
        Invoke-GitFork clone --quiet --local --no-checkout -- $Fonte $copia | Out-Host
        Invoke-GitFork -C $copia checkout --quiet --detach $Registro.commit | Out-Host
        Invoke-GitFork -C $copia apply --check $patch | Out-Host
        Invoke-GitFork -C $copia apply $patch | Out-Host
        Push-Location -LiteralPath $copia
        try {
            [Environment]::SetEnvironmentVariable('RUSTFLAGS',$Registro.rustFlags,'Process')
            [Environment]::SetEnvironmentVariable('CARGO_ENCODED_RUSTFLAGS',$null,'Process')
            $env:CARGO_TARGET_DIR = $targetAnr
            Assert-FilaLivre
            & cargo build --release --locked -j 4 -p clancy --bin clancy | Out-Host
            if ($LASTEXITCODE) { throw 'O porte ANR não compilou nesta tag.' }
            Assert-FilaLivre
            & cargo test --release --locked -j 4 -p clancy-gpu --lib anr | Out-Host
            if ($LASTEXITCODE) { throw 'O teste local do porte ANR falhou.' }
        } finally { Pop-Location }
        Assert-FilaLivre
        $produto = Join-Path $targetAnr 'release\clancy.exe'
        $shaAnr = Hash-Arquivo $produto
        [IO.File]::Copy($produto,$binAnr,$false)
        if ((Hash-Arquivo $binAnr) -cne $shaAnr) { throw 'Cópia da variante ANR divergente.' }
        return [ordered]@{ baseCommit=$Registro.commit; baseSha256=$Registro.sha256; binario='clancy-anr.exe'
            sha256=$shaAnr; dllSha256=$dllSha; patchSha256=(Hash-Arquivo $patch) }
    } finally {
        foreach ($key in $envAnterior.Keys) { [Environment]::SetEnvironmentVariable($key,$envAnterior[$key],'Process') }
        if ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($copia)) -ieq $area -and (Test-Path -LiteralPath $copia)) {
            Confirmar-Caminho $copia
            Confirmar-Arvore $copia
            Remove-Item -LiteralPath $copia -Recurse -Force
        }
    }
}

function Assert-FilaLivre {
    if (Test-Path -LiteralPath $pausa) { throw 'A fila está pausada.' }
    Confirmar-PCDisponivel
}

function Get-HashTree([string]$Diretorio, [switch]$SeguirSaveVerificado) {
    Get-ChildItem -LiteralPath $Diretorio -Recurse -FollowSymlink:$SeguirSaveVerificado -File -Force | Sort-Object FullName | ForEach-Object {
        [ordered]@{ arquivo = [IO.Path]::GetRelativePath($Diretorio, $_.FullName); sha256 = Hash-Arquivo $_.FullName }
    }
}

if ($Repo -ieq $repoLarpCity) { throw 'Use LarpCity oficial em Versões para instalar o ZIP verificado.' }
if ($SemMigrar -and (!$AtualizarDe -or !$EscolhaManual)) { throw 'Confirme a instalação isolada no lançador.' }

$refRelease = if ($Tag) { 'tags/' + [uri]::EscapeDataString($Tag) } else { 'latest' }
$release = if ($AtualizarDe) {
    if (!$Tag -or !$CommitEsperado) { throw 'Consulte e confirme a tag antes de atualizar.' }
    $estado = Ler-EstadoConsulta
    $notas = if ($estado.notas) { $estado.notas["$Repo/$Tag"] }
    @{ tag_name=$Tag; html_url="https://github.com/$Repo/releases/tag/$Tag"; body=$notas }
} else {
    Invoke-RestMethod "https://api.github.com/repos/$Repo/releases/$refRelease" -UserAgent 'release-inventory'
}
$Tag = $release.tag_name
if ($Tag -cnotmatch '^[A-Za-z0-9][A-Za-z0-9._-]*$' -or $Tag.EndsWith('.')) { throw 'Nome de tag incompatível com o caminho no Windows.' }
$referencia = "refs/tags/$Tag"
$uriGit = "https://github.com/$Repo.git"
$remotas = @(Invoke-GitFork ls-remote --exit-code $uriGit $referencia "$referencia^{}")
$refs = @{}
foreach ($linha in $remotas) {
    $hash, $nome = $linha -split "\t", 2
    $refs[$nome] = $hash
}
$tagObj = $refs[$referencia]
$commit = $refs["$referencia^{}"] ?? $tagObj
if ($commit -cnotmatch '^[0-9a-f]{40}$' -or $tagObj -cnotmatch '^[0-9a-f]{40}$') { throw 'Tag ou commit sem hash válido.' }

if (!$ResolucoesPorEnv -and $Repo -ieq 'skuza-oss/vodka' -and $Tag -ceq 'v0.4.7') {
    $ResolucoesPorEnv = '3840x2160','2560x1440','1920x1080','1664x936','1280x720'
}
if ($ResolucoesPorEnv -and $ResolucaoPadrao -cnotin $ResolucoesPorEnv) {
    throw 'A resolução padrão precisa estar entre as resoluções aceitas pelo fork.'
}

$slug = ($Repo.Split('/')[1] -replace '-larp$', '').ToLowerInvariant()
$versaoPasta = $Tag -replace '^v(?=\d)', ''
$id = ('fork-' + $slug + '-' + $Tag).ToLowerInvariant() -replace '[^a-z0-9]+', '-'
$id = $id.TrimEnd('-')
$root = Join-Path (Split-Path $PSScriptRoot) 'Sant-VI\forks'
$destino = Join-Path $root "$slug-$versaoPasta"
$proveniencia = Join-Path $destino 'proveniencia.json'
$catalogo = Join-Path $PSScriptRoot 'versoes.json'
$fonte = Join-Path $DiretorioTrabalho "fonte-$slug-$Tag"

Assert-FilaLivre
$dono = "owner=adicionar-$id pid=$PID"
Entrar-Trava $dono $false
$partial = $null
$novoDiretorioCriado = $false
$catalogoPublicado = $false
try {
    Assert-FilaLivre
    Confirmar-EspacoLivre $destino 2GB
    if (!(Test-Path -LiteralPath $destino)) { Confirmar-EspacoLivre $DiretorioTrabalho 6GB }
    foreach ($item in $destino,$proveniencia,$catalogo) { Confirmar-Caminho $item }
    $linhas = @(Ler-Catalogo)
    $anterior = $linhas | Where-Object id -CEQ $id
    $predecessor = $null
    if ($AtualizarDe) {
        $predecessor = $linhas | Where-Object id -CEQ $AtualizarDe
        if (!$predecessor.forks -or $predecessor.forks.repo -ine $Repo -or (!$EscolhaManual -and $predecessor.forks.sucessor) -or
            $predecessor.id -ceq $id -or $anterior) {
            throw 'A versão anterior ou a tag selecionada mudou. Consulte as releases novamente.'
        }
        $pastaAnterior = [IO.Path]::GetFullPath($predecessor.forks.instancia)
        if ([IO.Path]::GetDirectoryName($pastaAnterior) -ine $root) { throw 'Origem dos dados do fork inválida.' }
        Confirmar-Caminho $pastaAnterior
        if ((Hash-Arquivo $predecessor.exe) -cne $predecessor.sha256) { throw 'Executável do fork anterior diverge.' }
        if (Test-Path -LiteralPath $destino) { throw 'A pasta da nova tag já existe e requer revisão.' }
        if (!$CommitEsperado -or $commit -cne $CommitEsperado) { throw 'A tag mudou após a consulta; analise novamente antes de atualizar.' }
        $analise = Comparar-Fork $predecessor $Tag ([string]$release.body) -CommitAlvo $commit
        if ($analise.novoCommit -cne $commit -or ($analise.bloqueada -and !$SemMigrar)) { throw "Atualização bloqueada. $($analise.motivo)" }
        $cacheAtual = if ($SemMigrar) { 'isolado' } else { $analise.compatibilidade }
        if ($CacheConfirmado -and $cacheAtual -cne $CacheConfirmado) {
            throw 'O estado do cache mudou desde a confirmação. Consulte a tag novamente.'
        }
        Write-Host "Cache (${cacheAtual}): $($analise.motivo)"

    }
    $dadosAnteriores = $predecessor -and !$SemMigrar
    if ($anterior -and (!$anterior.forks -or $anterior.forks.repo -ine $Repo -or $anterior.forks.tag -cne $Tag -or
        $anterior.commit -cne $commit -or $anterior.forks.instancia -ine $destino)) {
        throw "ID em uso no catálogo: $id"
    }

    if (!(Test-Path -LiteralPath $destino)) {
        $null = [IO.Directory]::CreateDirectory($DiretorioTrabalho)
        if (!(Test-Path -LiteralPath $fonte)) {
            Invoke-GitFork clone --quiet --depth 1 --branch $Tag -- $uriGit $fonte
        }
        if ((Invoke-GitFork -C $fonte remote get-url origin) -ine $uriGit -or
            (Invoke-GitFork -C $fonte rev-parse HEAD) -cne $commit -or
            (Invoke-GitFork -C $fonte rev-parse $referencia) -cne $tagObj -or
            (Invoke-GitFork -C $fonte status --porcelain --untracked-files=all)) {
            throw 'A fonte isolada diverge da tag oficial ou possui alterações.'
        }
        $readme = Get-Content -LiteralPath (Join-Path $fonte 'README.md') -Raw
        $docs = $readme
        $envDocs = Join-Path $fonte 'docs\environment-variables.md'
        if (Test-Path -LiteralPath $envDocs -PathType Leaf) {
            $docs += [Environment]::NewLine + (Get-Content -LiteralPath $envDocs -Raw)
        }
        $receita = $readme
        $scriptRelease = Join-Path $fonte 'scripts\build-release.ps1'
        if (($readme -match '\bscripts[\\/]build-release\.ps1\b') -and (Test-Path -LiteralPath $scriptRelease -PathType Leaf)) {
            $receita += [Environment]::NewLine + (Get-Content -LiteralPath $scriptRelease -Raw)
        }
        if ($receita -cnotmatch '(?m)\bcargo build[^\r\n]* (?:-p|--package) ([a-z0-9][a-z0-9_-]*)\b') {
            throw 'A documentação precisa identificar o pacote Cargo do runtime.'
        }
        $pacote = $Matches[1]
        $manifestoCargo = Get-Content -LiteralPath (Join-Path $fonte "apps\$pacote\Cargo.toml") -Raw
        $binario = if ($manifestoCargo -cmatch '(?m)^\[\[bin\]\]\s*\r?\nname\s*=\s*"([a-z0-9][a-z0-9_-]*)"') {
            $Matches[1]
        } else { $pacote }
        $prefixos = [regex]::Matches($docs, '(?<![A-Z0-9_])([A-Z][A-Z0-9_]*)_DATA_DIR\b') |
            ForEach-Object { $_.Groups[1].Value } | Where-Object { $docs.Contains("$($_)_CACHE_DIR") } |
            Select-Object -Unique
        if (@($prefixos).Count -ne 1 -or
            $readme -notmatch '(?m)\brun\b[^\r\n]*--execute[^\r\n]*--console\s+series-[xs]\b') {
            throw 'O fork precisa documentar a CLI e os diretórios de dados e cache.'
        }
        $prefixo = [string]$prefixos
        $pipelineCacheEnv = $docs -cmatch ('\b' + $prefixo + '_PIPELINE_CACHE_DIR\b')
        $preloadOffline = $readme -cmatch '(?m)\bprepare-shaders\b[^\r\n]*--pipelines\b'
        $suportaPreload = $preloadOffline -or ($docs -cmatch ('\b' + $prefixo + '_PRELOAD\b'))
        $flagsRust = if ($receita -cmatch '\btarget-cpu=x86-64-v3\b') { '-C target-cpu=x86-64-v3' } else { $null }
        if ($predecessor.forks.resolucaoPorEnv -and !$ResolucoesPorEnv) {
            $srcSettings = Join-Path $fonte "crates\$prefixo-game\src\settings.rs"
            $settingsText = Get-Content -LiteralPath $srcSettings -Raw
            $setting = [regex]::Match($settingsText, '(?ms)key: "resolution",(?<body>.*?)\r?\n\s*\},')
            if (!$setting.Success -or !$setting.Groups['body'].Value.Contains(('env: Some("{0}_RESOLUTION")' -f $prefixo))) {
                throw 'Não foi possível confirmar a resolução via ambiente na nova tag.'
            }
            $ResolucoesPorEnv = @([regex]::Matches($setting.Groups['body'].Value, 'c\("(\d+x\d+)",') |
                ForEach-Object { $_.Groups[1].Value })
            $ResolucaoPadrao = $predecessor.forks.resolucaoPadrao
            if ($ResolucaoPadrao -cnotin $ResolucoesPorEnv) { throw 'A nova tag não declara a resolução padrão anterior.' }
        }
        $target = Join-Path $fonte 'target' 
        $envAnterior = @{}
        foreach ($chave in 'CARGO_TARGET_DIR','RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS') {
            $envAnterior[$chave] = [Environment]::GetEnvironmentVariable($chave,'Process')
        }
        Push-Location -LiteralPath $fonte
        try {
            $env:CARGO_TARGET_DIR = $target
            [Environment]::SetEnvironmentVariable('RUSTFLAGS',$flagsRust,'Process')
            [Environment]::SetEnvironmentVariable('CARGO_ENCODED_RUSTFLAGS',$null,'Process')
            $rust = (& rustc --version)
            if ($LASTEXITCODE -ne 0) { throw 'Toolchain Rust indisponível.' }
            & cargo build --locked --release -p $pacote --bin $binario -j 4
            if ($LASTEXITCODE -ne 0) { throw "Cargo falhou com código $LASTEXITCODE. Confira a saída do Cargo e do antivírus." }
        } finally {
            foreach ($chave in $envAnterior.Keys) {
                [Environment]::SetEnvironmentVariable($chave,$envAnterior[$chave],'Process')
            }
            Pop-Location
        }
        Assert-FilaLivre
        $exeFonte = Join-Path $target "release\$binario.exe"
        if (!(Test-Path -LiteralPath $exeFonte -PathType Leaf)) { throw 'Executável do build ausente. Confira os registros do antivírus.' }
        $partial = "$destino.partial-$([guid]::NewGuid().ToString('N'))"
        $bin = Join-Path $partial 'bin'
        $data = Join-Path $partial $(if ($dadosAnteriores) { 'data' } else { 'data\7952987A' })
        $null = [IO.Directory]::CreateDirectory($bin)
        $null = [IO.Directory]::CreateDirectory($data)
        $null = [IO.Directory]::CreateDirectory((Join-Path $partial 'cache\pipelines'))
        Copy-Item -LiteralPath $exeFonte -Destination $bin
        Copy-Item -LiteralPath (Join-Path $target 'shader-replace') -Destination $bin -Recurse
        foreach ($nome in 'LICENSE','NOTICE','VERSION') {
            $arquivo = Join-Path $fonte $nome
            if (Test-Path -LiteralPath $arquivo -PathType Leaf) { Copy-Item -LiteralPath $arquivo -Destination $partial }
        }

        $dlls = [ordered]@{
            'D3D12' = @('D3D12Core.dll','d3d12SDKLayers.dll')
            'dlss' = @('nvngx_dlss.dll','nvngx_dlssd.dll','nvngx_dlssg.dll')
            'fsr' = @('amd_fidelityfx_loader_dx12.dll','amd_fidelityfx_upscaler_dx12.dll','amd_fidelityfx_framegeneration_dx12.dll')
        }
        $fabricantes = @{D3D12='Microsoft Corporation';dlss='NVIDIA Corporation';fsr='Advanced Micro Devices'}
        $dependencias = foreach ($grupo in $dlls.Keys) {
            $grupoDestino = Join-Path $bin $grupo
            $null = [IO.Directory]::CreateDirectory($grupoDestino)
            foreach ($nome in $dlls[$grupo]) {
                $arquivo = Join-Path $instancia "bin\$grupo\$nome"
                Confirmar-Caminho $arquivo
                $assinatura = Get-AuthenticodeSignature -LiteralPath $arquivo
                if ($assinatura.Status -ne 'Valid' -or !$assinatura.SignerCertificate.Subject.Contains($fabricantes[$grupo])) {
                    throw "Dependência sem assinatura esperada: $arquivo"
                }
                Copy-Item -LiteralPath $arquivo -Destination $grupoDestino
                $sha = Hash-Arquivo (Join-Path $grupoDestino $nome)
                if ($sha -cne (Hash-Arquivo $arquivo)) { throw "Cópia de DLL divergente: $arquivo" }
                [ordered]@{ origem=$arquivo; sha256=$sha; assinante=$assinatura.SignerCertificate.Subject }
            }
        }

        $origemData = if ($dadosAnteriores) { Join-Path $pastaAnterior 'data' } else { Join-Path $save '7952987A' }
        Confirmar-Caminho $origemData
        $itensData = if ($dadosAnteriores) {
            Confirmar-Arvore $origemData (Join-Path $origemData '7952987A\saves')
            Get-ChildItem -LiteralPath $origemData -Force | ForEach-Object Name
        } else { 'settings.ini','saves','storage' }
        $iniOrigem = Join-Path $origemData $(if ($dadosAnteriores) { '7952987A\settings.ini' } else { 'settings.ini' })
        if (!(Test-Path -LiteralPath $iniOrigem -PathType Leaf)) { throw 'INI de origem ausente.' }
        foreach ($item in $itensData) {
            $origem = Join-Path $origemData $item
            Assert-FilaLivre
            Confirmar-Caminho $origem
            if (Test-Path -LiteralPath $origem -PathType Container) {
                Confirmar-Arvore $origem (Join-Path $origemData '7952987A\saves')
            }
            Copy-Item -LiteralPath $origem -Destination $data -Recurse -Force
        }
        $dadosCopiados = @(Get-HashTree $data)
        if ($dadosAnteriores) {
            $esperados = @(Get-HashTree $origemData -SeguirSaveVerificado)
            if (Compare-Object ($esperados | ConvertTo-Json -Compress) ($dadosCopiados | ConvertTo-Json -Compress)) {
                throw 'A migração não contém todos os arquivos originais do fork.'
            }
        }
        foreach ($arquivo in $dadosCopiados) {
            if ($arquivo.sha256 -cne (Hash-Arquivo (Join-Path $origemData $arquivo.arquivo))) {
                throw "Cópia dos dados divergente: $($arquivo.arquivo)"
            }
        }
        $exeSha = Hash-Arquivo (Join-Path $bin "$binario.exe")
        if ($exeSha -cne (Hash-Arquivo $exeFonte)) { throw 'Cópia do executável divergente.' }
        $assinaturaTag = if ((Invoke-GitFork -C $fonte cat-file -t $tagObj) -eq 'tag' -and
            (Invoke-GitFork -C $fonte cat-file -p $tagObj | Select-String '^-----BEGIN .*SIGNATURE-----$')) {
            & git -C $fonte verify-tag $Tag
            if ($LASTEXITCODE -ne 0) { throw 'A assinatura da tag não pôde ser validada.' }
            'verificada'
        } else { 'sem assinatura da tag' }
        $registro = [ordered]@{
            repo=$Repo; tag=$Tag; origem=$release.html_url; instancia=$destino; tipoOrigem='build-da-tag'
            commit=$commit; objetoTag=$tagObj; assinaturaTag=$assinaturaTag; rust=$rust
            cargoLockSha256=(Hash-Arquivo (Join-Path $fonte 'Cargo.lock'))
            pastaBuild=$target
            arquivoRelease=@($release.assets | Select-Object name,digest)
            pacote=$pacote; binario="$binario.exe"; prefixo=$prefixo; preload=$suportaPreload
            pipelineCacheEnv=$pipelineCacheEnv; preloadOffline=$preloadOffline; rustFlags=$flagsRust
            exe=(Join-Path $destino "bin\$binario.exe"); sha256=$exeSha
            ambiente=@{LARP_DATA_DIR=(Join-Path $destino 'data')}
            LARP_CACHE_DIR=(Join-Path $destino 'cache'); streamBudget='default'
            dependencias=@($dependencias); binarios=@(Get-HashTree $bin); dadosIniciais=$dadosCopiados
        }
        if ($Repo -ieq 'ka1qux/clancy-larp') {
            try { $registro.anrLocal = Preparar-VarianteAnr $registro $fonte $bin }
            catch {
                $registro.anrNota = "ANR indisponível nesta instalação: $($_.Exception.Message)"
                Write-Warning $registro.anrNota
            }
        }
        [IO.File]::WriteAllText((Join-Path $partial 'proveniencia.json'), ($registro | ConvertTo-Json -Depth 12))
        Assert-FilaLivre
        [IO.Directory]::Move($partial, $destino)
        $novoDiretorioCriado = $true
    }

    $registro = Get-Content -LiteralPath $proveniencia -Raw | ConvertFrom-Json -AsHashtable -DateKind String
    $exeRegistrado = $registro.binario ?? "$($registro.pacote).exe"
    Confirmar-Caminho $registro.exe
    if ($registro.repo -ine $Repo -or $registro.tag -cne $Tag -or $registro.commit -cne $commit -or
        $registro.objetoTag -cne $tagObj -or $registro.instancia -ine $destino -or
        $registro.exe -ine (Join-Path $destino "bin\$exeRegistrado") -or
        (Hash-Arquivo $registro.exe) -cne $registro.sha256) { throw 'Procedência da instância existente diverge.' }
    $runtimes = Join-Path $fonte 'scripts\get-runtimes.ps1'
    if (Test-Path -LiteralPath $runtimes -PathType Leaf) {
        # Leia os hashes da tag oficial. O script de terceiros nunca é executado.
        $receitaRuntimes = (Invoke-GitFork -C $fonte show "$($commit):scripts/get-runtimes.ps1") -join [Environment]::NewLine
        $streamline = [regex]::Match($receitaRuntimes, '(?ms)^    Streamline = @\{(.*?)^    \}')
        $dllsStreamline = [regex]::Matches($streamline.Value, "(?i)New-RuntimeFile '((?:sl\.[\w.]+|nvngx_dlssg)\.dll)' '([0-9a-f]{64})'")
        if ($dllsStreamline.Count) {
            $bin = Join-Path $destino 'bin'
            $destinoStreamline = Join-Path $bin 'streamline'
            Confirmar-Caminho $destinoStreamline
            $null = [IO.Directory]::CreateDirectory($destinoStreamline)
            $novasDeps = foreach ($dll in $dllsStreamline) {
                $nome = $dll.Groups[1].Value
                $sha = $dll.Groups[2].Value
                $fonteDll = Join-Path $instancia "bin-fg-streamline\streamline\$nome"
                $destinoDll = Join-Path $destinoStreamline $nome
                Confirmar-Caminho $fonteDll
                Confirmar-Caminho $destinoDll
                if (!(Test-Path -LiteralPath $destinoDll -PathType Leaf)) {
                    $assinatura = Get-AuthenticodeSignature -LiteralPath $fonteDll
                    if ($assinatura.Status -ne 'Valid' -or !$assinatura.SignerCertificate.Subject.Contains('NVIDIA Corporation') -or
                        (Hash-Arquivo $fonteDll) -ine $sha) { throw "Streamline diverge da tag: $fonteDll" }
                    Copy-Item -LiteralPath $fonteDll -Destination $destinoDll
                    [ordered]@{ origem=$fonteDll; sha256=$sha.ToUpperInvariant(); assinante=$assinatura.SignerCertificate.Subject }
                }
                if ((Hash-Arquivo $destinoDll) -ine $sha) { throw "Streamline divergente na instância: $destinoDll" }
            }
            if ($novasDeps) {
                $registro.dependencias = @($registro.dependencias) + @($novasDeps)
                $registro.binarios = @(Get-HashTree $bin)
                $tmpRegistro = "$proveniencia.$PID.tmp"
                try {
                    [IO.File]::WriteAllText($tmpRegistro, ($registro | ConvertTo-Json -Depth 12))
                    [IO.File]::Move($tmpRegistro, $proveniencia, $true)
                } finally { [IO.File]::Delete($tmpRegistro) }
            }
        }
    }
    $atalho = Join-Path $destino 'Abrir fork.cmd'
    Confirmar-Caminho $atalho
    if (!(Test-Path -LiteralPath $atalho)) {
        $script = Join-Path $PSScriptRoot 'jogar-fork.ps1'
        $texto = @"
@echo off
pwsh -NoProfile -File "$script" -Versao "$id" -Modo partida
if errorlevel 1 pause
"@
        [IO.File]::WriteAllText($atalho, $texto)
    }
    $reaproveitouShaders = $false
    if ($dadosAnteriores) {
        $controles = Join-Path (Split-Path $predecessor.exe) 'bindings.ini'
        $novosControles = Join-Path (Split-Path $registro.exe) 'bindings.ini'
        Confirmar-Caminho $controles
        Confirmar-Caminho $novosControles
        if (Test-Path -LiteralPath $controles -PathType Leaf) {
            Copy-Item -LiteralPath $controles -Destination $novosControles
            if ((Hash-Arquivo $controles) -cne (Hash-Arquivo $novosControles)) { throw 'Cópia dos controles do fork diverge.' }
        }
    }
    if ($predecessor) { Testar-CliFork $registro.exe ([bool]$registro.preloadOffline) }
    if (!$anterior) {
        $nomeFork = (Get-Culture).TextInfo.ToTitleCase($slug.Replace('-', ' '))
        $linha = [ordered]@{
            id=$id; nome="Fork · $nomeFork $Tag"; commit=$commit; base="$Repo · $Tag"
            descricao='A primeira abertura traduz shaders e compila pipelines no cache próprio do fork.'
            estado='experimental'; estadoNota='Compilada da tag oficial. Teste em jogo pendente.'; data=(Get-Date -Format yyyy-MM-dd)
            exe=$registro.exe; sha256=$registro.sha256; console=($predecessor.console ?? 'series-x')
            streamBudget=($predecessor.streamBudget ?? 'default'); partidaLiberada=$true
            ambiente=$registro.ambiente; LARP_CACHE_DIR=$registro.LARP_CACHE_DIR
            manifestoStore=(Join-Path $destino 'manifestos')
            scriptCandidata=(Join-Path $PSScriptRoot 'jogar-fork.ps1'); configCandidata=$proveniencia
            notas='Ajuste DLSS, geração de quadros e modo do upscaler em Configurações ou no menu F10 do fork.'
            forks=[ordered]@{
                repo=$Repo; tag=$Tag; origem=$release.html_url; instancia=$destino
                binario=$exeRegistrado; prefixo=$registro.prefixo; preload=$registro.preload
                pipelineCacheEnv=($registro.pipelineCacheEnv ?? $true); preloadOffline=[bool]$registro.preloadOffline
                resolucaoPorEnv=[bool]$ResolucoesPorEnv
                resolucaoPadrao=$(if ($ResolucoesPorEnv) { $ResolucaoPadrao } else { '' })
                resolucoes=@($ResolucoesPorEnv | Where-Object { $_ } | Select-Object -Unique)
            }
        }
        if ($registro.anrLocal) { $linha.forks.anrLocal = $registro.anrLocal }
        if ($registro.anrNota) { $linha.estadoNota += " $($registro.anrNota)" }
        if ($predecessor) {
            if (!$EscolhaManual) { $predecessor.forks.sucessor = $id }
            $linha.forks.predecessor = $predecessor.id
            $novas = @(foreach ($entrada in $linhas) {
                if ($entrada.id -ceq $predecessor.id) { $linha }
                $entrada
            })
        } else {
            $novas = @($linhas[0],$linha) + @($linhas | Select-Object -Skip 1)
        }
        $tmp = "$catalogo.$([guid]::NewGuid().ToString('N')).tmp"
        try {
            $movidosCache = [ordered]@{}
            $marcouCacheAnterior = $false
            if ($dadosAnteriores -and $analise.compatibilidade -ceq 'compatível') {
                $binAnterior = Join-Path $pastaAnterior 'bin'
                $binNovo = Join-Path $destino 'bin'
                Confirmar-Arvore $binAnterior
                Confirmar-Arvore $binNovo
                $depsAnteriores = @(Get-HashTree $binAnterior | Where-Object { $_.arquivo -cne $predecessor.forks.binario -and $_.arquivo -cne 'bindings.ini' -and
                    !($_.arquivo -ceq 'clancy-anr.exe' -and $_.arquivo -ceq $predecessor.forks.anrLocal.binario -and
                      $_.sha256 -ieq $predecessor.forks.anrLocal.sha256) } | Sort-Object arquivo)
                $depsNovas = @(Get-HashTree $binNovo | Where-Object { $_.arquivo -cne $exeRegistrado -and $_.arquivo -cne 'bindings.ini' -and
                    !($_.arquivo -ceq 'clancy-anr.exe' -and $_.arquivo -ceq $registro.anrLocal.binario -and
                      $_.sha256 -ieq $registro.anrLocal.sha256) } | Sort-Object arquivo)
                if (($depsAnteriores | ConvertTo-Json -Compress) -cne ($depsNovas | ConvertTo-Json -Compress)) {
                    throw 'As bibliotecas locais ou shaders de substituição diferem. A previsão de cache precisa de revisão.'
                }
                $cacheAnterior = Join-Path $pastaAnterior 'cache'
                $cacheNovo = Join-Path $destino 'cache'
                $reciboNovo = Join-Path $cacheNovo 'preload-concluido.sha256'
                $marcadorNovo = Join-Path $cacheNovo 'preload-validar.sha256'
                foreach ($local in 'shaders','pipelines') {
                    $origem = Join-Path $cacheAnterior $local
                    $alvoCache = Join-Path $cacheNovo $local
                    Confirmar-Caminho $origem
                    Confirmar-Caminho $alvoCache
                    if (!(Test-Path -LiteralPath $origem -PathType Container)) { continue }
                    Confirmar-Arvore $origem
                    if (Test-Path -LiteralPath $alvoCache) { [IO.Directory]::Delete($alvoCache, $false) }
                    [IO.Directory]::Move($origem, $alvoCache)
                    $movidosCache[$origem] = $alvoCache
                }
                if (!$movidosCache.Count) { throw 'O cache previsto para migração não existe mais.' }
                $reciboVelho = Join-Path $cacheAnterior 'preload-concluido.sha256'
                $reciboOrigem = Join-Path $cacheNovo 'preload-origem.sha256'
                Confirmar-Caminho $reciboVelho
                Confirmar-Caminho $reciboOrigem
                [IO.File]::Move($reciboVelho, $reciboOrigem)
                $movidosCache[$reciboVelho] = $reciboOrigem
                $cacheAnteriorFrio = Join-Path $cacheAnterior 'preload-limpo'
                Confirmar-Caminho $cacheAnteriorFrio
                if (!(Test-Path -LiteralPath $cacheAnteriorFrio)) {
                    [IO.File]::WriteAllText($cacheAnteriorFrio, [DateTimeOffset]::UtcNow.ToString('o'))
                    $marcouCacheAnterior = $true
                }
                [IO.File]::WriteAllText($reciboNovo, [string]$registro.sha256)
                [IO.File]::WriteAllText($marcadorNovo, [string]$registro.sha256)
                $reaproveitouShaders = $true
            }
            [IO.File]::WriteAllText($tmp, ((ConvertTo-Json -InputObject $novas -Depth 14) + [Environment]::NewLine))
            [IO.File]::Replace($tmp, $catalogo, "$catalogo.antes-$id.bak")
            $catalogoPublicado = $true
        } catch {
            foreach ($origem in $movidosCache.Keys) {
                $atual = $movidosCache[$origem]
                if (Test-Path -LiteralPath $atual -PathType Container) { [IO.Directory]::Move($atual, $origem) }
                else { [IO.File]::Move($atual, $origem) }
            }
            if ($marcouCacheAnterior) { [IO.File]::Delete($cacheAnteriorFrio) }
            throw
        } finally { [IO.File]::Delete($tmp) }
    }
    if ($predecessor) {
        Write-Host "Anterior preservada: $($predecessor.id). Cópia dos dados conferida por SHA-256."
        if ($SemMigrar) { Write-Host 'Instalação isolada iniciada com uma cópia dos dados originais do João.' }
        if ($reaproveitouShaders) {
            Write-Host 'Cache de shaders e pipelines migrado sem cópia. Identidade de fonte e dependências verificadas. Hits serão conferidos na próxima sessão.'
        } elseif ($analise.compatibilidade -eq 'reaquecer') {
            Write-Host "A nova versão precisa aquecer. $($analise.motivo)"
        } else {
            Write-Host 'O cache anterior já estava frio.'
        }
    }
    Write-Host "Fork registrado. Instância: $destino"
    Write-Host "Procedência: $proveniencia"
    Write-Host "Modo seco: pwsh -NoProfile -File jogar-fork.ps1 -Versao $id"
} catch {
    $falha = $_
    # Só a área de staging da instalação atual pode ser desfeita.
    if (!$catalogoPublicado -and $AtualizarDe) {
        $temporario = if ($novoDiretorioCriado) { $destino } else { $partial }
        if ($temporario -and (Test-Path -LiteralPath $temporario -PathType Container)) {
            $alvo = [IO.Path]::GetFullPath($temporario)
            if ([IO.Path]::GetDirectoryName($alvo) -ieq $root -and
                ($alvo -ieq $destino -or $alvo.StartsWith("$destino.partial-", 'OrdinalIgnoreCase'))) {
                Confirmar-Caminho $alvo
                Confirmar-Arvore $alvo
                Remove-Item -LiteralPath $alvo -Recurse -Force
            }
        }
    }
    throw $falha
} finally { Remover-MarcadorProprio $trava $dono }
