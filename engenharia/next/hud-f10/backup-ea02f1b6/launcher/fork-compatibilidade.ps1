function Git-ComparacaoFork([string]$Repositorio, [string[]]$Argumentos) {
    $saida = & git -C $Repositorio -c http.userAgent=release-inventory -c credential.helper= -c http.extraHeader= -c http.lowSpeedLimit=1 -c http.lowSpeedTime=8 @Argumentos
    if ($LASTEXITCODE -ne 0) { throw 'Não foi possível verificar as referências públicas do fork.' }
    $saida
}

function Comparar-Fork($Atual, [string]$Tag, [string]$Notas, [switch]$ApenasLocal, [switch]$SomenteFonte, [string]$CommitAlvo) {
    $repo = $Atual.forks.repo
    if ($repo -cnotmatch '^[a-zA-Z0-9][a-zA-Z0-9-]*/[a-zA-Z0-9][a-zA-Z0-9_.-]*$' -or
        $Atual.forks.tag -cnotmatch '^[a-zA-Z0-9][a-zA-Z0-9._-]*$' -or $Tag -cnotmatch '^[a-zA-Z0-9][a-zA-Z0-9._-]*$' -or
        $Atual.commit -cnotmatch '^[a-f0-9]{40}$') { throw 'Identidade de fork inválida.' }
    $git = Join-Path $PSScriptRoot ('atualizacoes\fontes\' + $repo.Replace('/','\'))
    Confirmar-Caminho $git
    $null = [IO.Directory]::CreateDirectory($git)
    if (!(Test-Path -LiteralPath (Join-Path $git 'HEAD'))) {
        $null = Git-ComparacaoFork $git @('init','--bare','--quiet')
    }
    $antiga = "refs/tags/$($Atual.forks.tag)"
    $nova = "refs/tags/$Tag"
    $refsConferidas = $false
    if ($CommitAlvo) {
        $baseLocal = & git -C $git rev-parse --verify --quiet "$antiga^{commit}" 2>$null
        $alvoLocal = & git -C $git rev-parse --verify --quiet "$nova^{commit}" 2>$null
        $refsConferidas = $baseLocal -ceq $Atual.commit -and $alvoLocal -ceq $CommitAlvo
    }
    if (!$ApenasLocal -and !$refsConferidas) {
        $null = Git-ComparacaoFork $git @('fetch','--quiet','--depth','1','--no-tags',
            "https://github.com/$repo.git", ("+{0}:{0}" -f $antiga), ("+{0}:{0}" -f $nova))
    }
    $base = Git-ComparacaoFork $git @('rev-parse', "$antiga^{commit}")
    $alvo = Git-ComparacaoFork $git @('rev-parse', "$nova^{commit}")
    if ($base -cne $Atual.commit) { throw 'A tag instalada diverge do commit registrado no catálogo.' }
    if ($CommitAlvo -and $alvo -cne $CommitAlvo) { throw 'A tag escolhida mudou depois da consulta.' }

    $arquivos = @(Git-ComparacaoFork $git @('diff','--name-only','--no-renames',$base,$alvo,'--'))
    $runtime = @($arquivos | Where-Object { $_ -cnotmatch '^(launcher/|docs/|\.github/|(?:README|CHANGELOG|LICENSE|NOTICE)(?:\.[^/]+)?$)' })
    $chaves = @($runtime | Where-Object {
        $_ -cmatch '(?:^|/)(?:settings|config|options|bindings)(?:/|[_.-])|^apps/[^/]+/src/main\.rs$|^scripts/get-runtimes\.ps1$'
    })
    $mudancas = @(Git-ComparacaoFork $git @('diff','--no-ext-diff','--unified=0',$base,$alvo,'--',':(icase)CHANGELOG*',':(glob,icase)docs/**/CHANGELOG*') |
        Where-Object { $_ -cmatch '^\+[^+]' } | Select-Object -First 100)
    if ($SomenteFonte) { return @{ novoCommit=$alvo; arquivos=$arquivos; changelog=$mudancas; config=[bool]$chaves.Count } }
    $auditado = $repo -ieq 'skuza-oss/vodka' -and
        $base -ceq '4cfce857a424d3b28f400f40bdc81bf755816762' -and
        $alvo -ceq '1bd5988076148fa28a465ee4a358e5dcf67865fe' -and
        $runtime.Count -eq 1 -and $runtime[0] -ceq 'crates/larp-gpu/src/host.rs'
    $declaraQuebra = $Notas -match '(?im)^\s*(?:[-*]\s*)?(?:\*\*)?cache(?:\*\*)?\s*[:=]\s*(?:incompatible|breaking|reset|invalidat|full)'
    $declaraSemImpacto = $Notas -match '(?im)^\s*(?:[-*]\s*)?(?:\*\*)?cache(?:\*\*)?\s*[:=]\s*(?:none|compatible)\b'
    $cacheAlterado = @($runtime | Where-Object {
        $_ -match '(?i)(?:manifest|pipeline|shader|dxil|Cargo\.lock|rust-toolchain|dependenc)'
    })
    $identidadeIgual = !$declaraQuebra -and (!$runtime.Count -or $auditado)
    $cache = Join-Path $Atual.forks.instancia 'cache'
    $recibo = Join-Path $cache 'preload-concluido.sha256'
    Confirmar-Caminho $recibo
    $iniFork = Join-Path $Atual.forks.instancia 'data\7952987A\settings.ini'
    Confirmar-Caminho $iniFork
    $iniConfigurado = Test-Path -LiteralPath $iniFork -PathType Leaf
    $iniTemCaminho = $iniConfigurado -and
        ((Get-Content -LiteralPath $iniFork) -match '^\s*(?:pipeline_cache_dir|cache_dir|data_dir|shader_replace)\s*=\s*(?!default(?:\s|$))[^;#\s]')
    $binVerificado = $false
    if ($identidadeIgual) {
        $bin = Split-Path $Atual.exe
        $proveniencia = Join-Path $Atual.forks.instancia 'proveniencia.json'
        Confirmar-Caminho $bin
        Confirmar-Caminho $proveniencia
        if (Test-Path -LiteralPath $proveniencia -PathType Leaf) {
            $registro = Get-Content -LiteralPath $proveniencia -Raw | ConvertFrom-Json
            Confirmar-Arvore $bin
            $esperados = @($registro.binarios | ForEach-Object { "$($_.arquivo)=$($_.sha256)" })
            $locais = @(Get-ChildItem -LiteralPath $bin -File -Recurse -Force | ForEach-Object {
                $relativo = [IO.Path]::GetRelativePath($bin, $_.FullName)
                if ($relativo -ceq 'clancy-anr.exe' -and $Atual.forks.anrLocal.binario -ceq $relativo -and
                    $Atual.forks.anrLocal.baseCommit -ceq $base -and $Atual.forks.anrLocal.baseSha256 -ieq $Atual.sha256 -and
                    (Hash-Arquivo $_.FullName) -ieq $Atual.forks.anrLocal.sha256) { return }
                if ($relativo -cne 'bindings.ini') { "$relativo=$(Hash-Arquivo $_.FullName)" }
            })
            $binVerificado = $registro.commit -ceq $base -and $esperados.Count -gt 0 -and
                !(Compare-Object $esperados $locais)
        }
    }
    $identidadeIgual = $identidadeIgual -and $binVerificado
    $impedeMigracao = $chaves.Count -gt 0 -or !$iniConfigurado -or [bool]$iniTemCaminho
    $aquecido = (Test-Path -LiteralPath $recibo -PathType Leaf) -and
        (Get-Content -LiteralPath $recibo -Raw).Trim() -ceq $Atual.sha256
    if ($aquecido -and $Atual.forks.preloadOffline) {
        $shaders = Join-Path $cache 'shaders'
        Confirmar-Caminho $shaders
        $aquecido = [bool](Get-ChildItem -LiteralPath $shaders -Force -ErrorAction SilentlyContinue | Select-Object -First 1)
    }
    $motivo = if (!$iniConfigurado -or $iniTemCaminho) { 'O INI não pôde ser migrado com segurança; confira os caminhos personalizados do fork.' }
        elseif ($chaves.Count) { 'Configuração, dependências ou CLI mudaram; mantenha a versão anterior até revisar a migração.' }
        elseif ($declaraQuebra) { 'A release declara quebra de compatibilidade do cache.' }
        elseif (!$binVerificado -and (!$runtime.Count -or $auditado)) { 'O binário ou os arquivos locais divergiram da procedência registrada.' }
        elseif ($auditado) { 'O diff só altera a apresentação sem bordas; tradutor, blobs e históricos de pipelines são iguais.' }
        elseif ($identidadeIgual -and $declaraSemImpacto) { 'A release declara cache compatível e o código do runtime está igual.' }
        elseif ($identidadeIgual) { 'O código do runtime, o tradutor, os replacements e as receitas de build estão iguais.' }
        elseif ($cacheAlterado.Count) { "A identidade do cache pode ter mudado em $($cacheAlterado[0])." }
        else { 'Há alterações no runtime sem prova de que o cache continua válido.' }
    [ordered]@{
        novoCommit=$alvo; compatibilidade=$(if (!$identidadeIgual) {'reaquecer'} elseif ($aquecido) {'compatível'} else {'frio'})
        bloqueada=$impedeMigracao; motivo=$motivo; arquivos=@($arquivos); changelog=$mudancas; config=[bool]$chaves.Count
    }
}
function Testar-CliFork([string]$Exe, [bool]$PreloadOffline) {
    Confirmar-Caminho $Exe
    foreach ($opcao in '--version','run --help','--help') {
        $inicio = [Diagnostics.ProcessStartInfo]::new($Exe)
        $inicio.WorkingDirectory = Split-Path $Exe
        $inicio.CreateNoWindow = $true
        $inicio.UseShellExecute = $false
        $inicio.RedirectStandardOutput = $true
        $inicio.RedirectStandardError = $true
        foreach ($nome in @($inicio.Environment.Keys)) {
            if ($nome -match '^(LARP_|CLANCY_|DARNER_|VKD3D_|RUST_LOG$)') { $null = $inicio.Environment.Remove($nome) }
        }
        foreach ($arg in $opcao.Split(' ')) { $inicio.ArgumentList.Add($arg) }
        $processo = [Diagnostics.Process]::Start($inicio)
        try {
            $saida = $processo.StandardOutput.ReadToEndAsync()
            $erros = $processo.StandardError.ReadToEndAsync()
            if (!$processo.WaitForExit(15000)) {
                $processo.Kill($true)
                throw "A verificação $opcao excedeu 15 segundos."
            }
            if ($processo.ExitCode -ne 0) { throw "Verificação $opcao falhou: $($erros.GetAwaiter().GetResult())" }
            $texto = $saida.GetAwaiter().GetResult()
            if (!$texto.Trim() -or ($opcao -eq 'run --help' -and ($texto -notmatch '--execute' -or $texto -notmatch '--console')) -or
                ($opcao -eq '--help' -and $PreloadOffline -and $texto -notmatch 'prepare-shaders')) {
                throw "A nova CLI diverge da configuração do lançador ($opcao)."
            }
            if ($opcao -eq '--version') { Write-Host "CLI verificada sem iniciar o título: $($texto.Trim())" }
        } finally { $processo.Dispose() }
    }
}
function Observar-CacheFork($Processo, [switch]$Anr, [switch]$XeFG) {
    $xefgStatus = 'XeFG solicitado. A sessão terminou sem confirmação de quadros gerados.'
    $anrStatus = "ANR solicitado. A sessão terminou sem confirmação de interpolação."
    $leitores = @($Processo.StandardOutput, $Processo.StandardError)
    $tarefas = @($leitores[0].ReadLineAsync(), $leitores[1].ReadLineAsync())
    $hits = 0L
    $misses = 0L
    $manifestoCarregado = $false
    while ($null -ne $tarefas[0] -or $null -ne $tarefas[1]) {
        if ($null -ne $tarefas[0] -and $null -ne $tarefas[1]) {
            $canal = [Threading.Tasks.Task]::WaitAny([Threading.Tasks.Task[]]$tarefas)
        } else {
            $canal = if ($null -ne $tarefas[0]) { 0 } else { 1 }
        }
        $linha = $tarefas[$canal].GetAwaiter().GetResult()
        if ($null -eq $linha) {
            $tarefas[$canal] = $null
            continue
        }
        if ($canal -eq 0) { [Console]::Out.WriteLine($linha) } else { [Console]::Error.WriteLine($linha) }
        $limpa = $linha -replace '\x1b\[[0-?]*[ -/]*[@-~]', ''
        if ($limpa.Contains('pipeline warm manifest: loaded')) { $manifestoCarregado = $true }
        if ($Anr) {
            $estadoAnr = Ler-EstadoAnr $limpa
            if ($estadoAnr -and $estadoAnr -ne $anrStatus) {
                $anrStatus = $estadoAnr
                Escrever-Etapa jogar ativo $anrStatus
            }
        }
        if ($XeFG) {
            $estado = Ler-EstadoIntelXeFG $limpa
            if ($estado -and $estado -ne $xefgStatus) {
                $xefgStatus = $estado
                Escrever-Etapa jogar ativo $xefgStatus
            }
        }
        if ($limpa -cmatch 'prepared\s+\d+/\d+\s+shaders\s+\((\d+) cached,\s+(\d+) newly translated') {
            $hits = [long]$Matches[1]
            $misses = [long]$Matches[2]
        } elseif ($limpa.Contains('shaders: from the cache and translated so far')) {
            $h = [regex]::Match($limpa, '\bhits=(\d+)\b')
            $m = [regex]::Match($limpa, '\bmisses=(\d+)\b')
            if ($h.Success -and $m.Success) {
                $hits = [long]$h.Groups[1].Value
                $misses = [long]$m.Groups[1].Value
            }
        }
        $tarefas[$canal] = $leitores[$canal].ReadLineAsync()
    }
    if ($Anr) { [Console]::Out.WriteLine("INFO $anrStatus") }
    [pscustomobject]@{ Hits=$hits; Misses=$misses; ManifestoCarregado=$manifestoCarregado; AnrStatus=$(if ($Anr) { $anrStatus }); XeFGStatus=$(if ($XeFG) { $xefgStatus }) }
}

function Classificar-HitsFork([long]$Hits, [long]$Misses) {
    if ($Hits + $Misses -lt 256) { return 'pendente' }
    if ($Misses * 4 -ge $Hits + $Misses) { return 'divergente' }
    return 'confirmado'
}

function Registrar-ValidacaoCacheFork([string]$Cache, $Item, [string]$Modo, $Medicao) {
    $estado = Classificar-HitsFork $Medicao.Hits $Medicao.Misses
    if ($estado -eq 'pendente') {
        [Console]::Out.WriteLine("INFO Cache migrado: amostra insuficiente ($($Medicao.Hits) hits, $($Medicao.Misses) misses).")
        return
    }
    $resultado = Join-Path $Cache 'preload-metrica.json'
    $divergencia = Join-Path $Cache 'preload-divergencia.txt'
    $recibo = Join-Path $Cache 'preload-concluido.sha256'
    $limpeza = Join-Path $Cache 'preload-limpo'
    $pendente = Join-Path $Cache 'preload-validar.sha256'
    foreach ($caminho in $resultado,$divergencia,$recibo,$limpeza,$pendente) { Confirmar-Caminho $caminho }
    [IO.File]::WriteAllText($resultado, (ConvertTo-Json -Compress -InputObject @{
        utc=[DateTimeOffset]::UtcNow.ToString('o'); versao=$Item.id; commit=$Item.commit
        modo=$Modo; hits=$Medicao.Hits; misses=$Medicao.Misses; estado=$estado
    }))
    $contagem = "$($Medicao.Hits) hits, $($Medicao.Misses) misses"
    if ($estado -eq 'divergente') {
        $aviso = "O cache migrado teve muitos misses ($contagem). Use Aquecer antes da próxima partida."
        [IO.File]::WriteAllText($divergencia, $aviso)
        [IO.File]::WriteAllText($limpeza, [DateTimeOffset]::UtcNow.ToString('o'))
        [IO.File]::Delete($recibo)
        [Console]::Error.WriteLine("WARN $aviso")
    } else {
        [Console]::Out.WriteLine("INFO Cache migrado confirmado ($contagem).")
    }
    [IO.File]::Delete($pendente)
}
