. (Join-Path $PSScriptRoot 'galeria.ps1')
$raiz = 'C:\Users\joaop\Projetos\CNF-v1.2.4'
$instancia = Join-Path $raiz 'Larp-teste'
$save = Join-Path $instancia 'data'
$saveComum = Join-Path $save '7952987A\saves'
$ini = Join-Path $save '7952987A\settings.ini'
$cacheComum = Join-Path $instancia 'cache'
$evidencias = Join-Path $raiz 'evidencias'
$backups = Join-Path $evidencias 'saves-backup'
$mestre = Join-Path $evidencias 'manifesto-do-joao\warm-manifest-v1.bin'
$armazemNovo = 'C:\Users\joaop\Projetos\Sant-VI\laboratorio\manifestos'
if (Test-Path -LiteralPath $armazemNovo) {
    $armazem = $armazemNovo
} else {
    $legado = Get-Item -LiteralPath 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua' -Force -ErrorAction SilentlyContinue
    $destinoLegado = if ($legado) { $legado.ResolveLinkTarget($true) } else { $null }
    $armazem = Join-Path $(if ($destinoLegado) { $destinoLegado.FullName } else { 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua' }) 'manifestos'
}
# C:\ReC-relatorios é a junção de trabalho já usada pela fila.
$relatorios = Get-Item -LiteralPath 'C:\ReC-relatorios' -Force
$destinoRelatorios = $relatorios.ResolveLinkTarget($true)
$baseRelatorios = if ($destinoRelatorios) { $destinoRelatorios.FullName } else { $relatorios.FullName }
$orq = Join-Path $baseRelatorios '_work\orq'
$pausa = Join-Path $orq 'pausa-fila.txt'
$trava = Join-Path $orq 'lock-pesado.txt'
$travaArquivo = Join-Path $orq 'lock-arquivamento.txt'
$alerta = Join-Path $evidencias 'ALERTA-PASTA-DO-JOGO.txt'
$ferramentas = Join-Path $raiz 'ferramentas'
$sessoes = Join-Path $PSScriptRoot 'sessoes'
$pesados = 'larp','clancy','clancy-anr','vodka','SantVi','ciclo1-anr','fork-vodka-v0-4-8-anr','larpcity-v1-3-0-anr','ciclo1-xefg','fork-vodka-v0-4-8-xefg','larpcity-v1-3-0-xefg','leonida','sant-vi-ng*','game_scarlett_master','cargo','rustc','link','cl'
$somenteExecucao = 'LARP_PRELOAD','LARP_KEEP_GRAPHICS_PIPELINES','LARP_KEEP_DRAWN_PIPELINES',
    'LARP_KEEP_WORLD_LOAD','LARP_QUAD_PREWARM','LARP_QUAD_VARIANT_WAIT','LARP_PIPELINE_WAIT_MS',
    'LARP_PIPELINE_HOLD_PRIORITY','LARP_PIPELINE_BLOBS_MEMORY_MB','LARP_WORKER_STACK_MB',
    'LARP_LOG','LARP_CARD_TIMES','LARP_RT_CARD_DETAIL','LARP_RT_SKIP_POSTBUILD_UAV',
    'LARP_SHADER_SAVE','LARP_SHADER_SAVE_ONLY','LARP_WARM_MANIFEST'

function Ler-Catalogo {
    $lista = @(Get-Content -LiteralPath (Join-Path $PSScriptRoot 'versoes.json') -Raw | ConvertFrom-Json -AsHashtable -DateKind String)
    if (!$lista.Count) { throw 'O catálogo está vazio.' }
    $ids = @{}
    foreach ($item in $lista) {
        if ($item.id -cnotmatch '^[a-z0-9]+(?:-[a-z0-9]+)*$' -or $ids.ContainsKey($item.id) -or !$item.nome -or
            $item.estado -notin 'em-uso','oficial','referencia','candidata','retida','experimental','validada' -or $item.data -notmatch '^\d{4}-\d{2}-\d{2}$') {
            throw "Entrada inválida ou ID repetido em versoes.json: $($item.id)"
        }
        $ids[$item.id] = $true
        $item
    }
}

function Hash-Texto([string]$Texto) {
    [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($Texto)))
}

function Hash-Arquivo([string]$Caminho) {
    (Get-FileHash -LiteralPath $Caminho -Algorithm SHA256 -ErrorAction Stop).Hash
}

function Hash-Ambiente($Ambiente) {
    [string[]]$partes = @($Ambiente.Keys | ForEach-Object { "$_=$($Ambiente[$_])" })
    [Array]::Sort($partes, [StringComparer]::Ordinal)
    Hash-Texto (ConvertTo-Json -InputObject $partes -Compress)
}

function Confirmar-Caminho([string]$Caminho) {
    for ($atual = [IO.Path]::GetFullPath($Caminho); $atual; $atual = [IO.Path]::GetDirectoryName($atual)) {
        if (Test-Path -LiteralPath $atual) {
            if ((Get-Item -LiteralPath $atual -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
                throw "Caminho redirecionado por link ou junção: $atual"
            }
        }
    }
}

function Confirmar-Arvore([string]$Caminho, [string]$JuncaoSave = '') {
    foreach ($item in Get-ChildItem -LiteralPath $Caminho -Force) {
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            if ($item.FullName -ine $JuncaoSave -or $item.LinkType -ne 'Junction' -or $item.LinkTarget -ine $saveComum) {
                throw "Link ou junção inesperada: $($item.FullName)"
            }
            Confirmar-Caminho $saveComum
            Confirmar-Arvore $saveComum
            continue
        }
        if ($item.PSIsContainer) { Confirmar-Arvore $item.FullName $JuncaoSave }
    }
}

# Executar sob a trava do launcher. Preserva os slots privados antes da primeira vinculação.
function Vincular-SaveComum([string]$Dados) {
    $pasta = Join-Path $Dados '7952987A'
    $local = Join-Path $pasta 'saves'
    Confirmar-Caminho $pasta
    Confirmar-Caminho $saveComum
    if (!(Test-Path -LiteralPath $saveComum -PathType Container)) { throw "Save principal ausente: $saveComum" }
    if ($local -ieq $saveComum) { return }
    $item = Get-Item -LiteralPath $local -Force -ErrorAction SilentlyContinue
    if ($item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        if ($item.LinkType -ne 'Junction' -or $item.LinkTarget -ine $saveComum) { throw "Destino de saves inesperado: $local" }
        return
    }
    $reserva = $null
    if ($item) {
        Confirmar-Arvore $local
        $reserva = Join-Path (Split-Path $Dados) ("backup-saves/antes-do-compartilhamento-" + [guid]::NewGuid().ToString('N'))
        Confirmar-Caminho $reserva
        [void][IO.Directory]::CreateDirectory((Split-Path $reserva))
        [IO.Directory]::Move($local, $reserva)
    }
    try {
        $null = New-Item -ItemType Junction -Path $local -Target $saveComum -ErrorAction Stop
    } catch {
        if ($reserva -and !(Test-Path -LiteralPath $local)) { [IO.Directory]::Move($reserva, $local) }
        throw
    }
}

function Ler-OpcoesOficiais {
    $opcoes = @{frame_rate='60'; stream_budget='default'}
    $arquivo = Join-Path $instancia 'options.ini'
    if (Test-Path -LiteralPath $arquivo) {
        foreach ($linha in Get-Content -LiteralPath $arquivo) {
            $texto = ($linha -replace '[;#].*$', '').Trim()
            if (!$texto) { continue }
            $nome, $valor = $texto -split '=', 2
            $nome = $nome.Trim()
            if ($null -eq $valor -or !$opcoes.ContainsKey($nome)) { throw "Opção inválida em options.ini: $linha" }
            $opcoes[$nome] = $valor.Trim().ToLowerInvariant()
        }
    }
    if ($opcoes.frame_rate -notin '30','40','60') { throw 'options.ini: frame_rate deve ser 30, 40 ou 60.' }
    $opcoes
}

function Resolver-Versao($Item, $ReceitaAnr, $ReceitaXeFG) {
    if (![IO.Path]::IsPathFullyQualified([string]$Item.exe) -or $Item.sha256 -notmatch '^[a-f0-9]{64}$' -or
        $Item.console -cnotin 'series-s','series-x' -or $Item.ambiente -isnot [Collections.IDictionary] -or
        ($Item.manifestoIdentidade -and $Item.manifestoIdentidade -notmatch '^[a-f0-9]{64}$')) {
        throw "Confira exe, sha256, console, ambiente e manifestoIdentidade na entrada $($Item.id)."
    }
    $exe = [IO.Path]::GetFullPath($Item.exe)
    $ambiente = @{}
    foreach ($nome in $Item.ambiente.Keys) {
        $valor = $Item.ambiente[$nome]
        if ($nome -cnotmatch '^(?:LARP|VKD3D)_[A-Z0-9_]+$' -or $nome -match '^LARP_(?:CACHE_DIR|PRELOAD(?:_.*)?|RESOLUTION|NATIVE_OUTPUT|NATIVE_SIZE|UPSCALER(?:_SCALE|_MODE)?|FRAME_GENERATION|FRAME_GENERATOR)$' -or
            $valor -isnot [string] -or !$valor -or $valor -match '[\x00\r\n]') {
            throw "Variável inválida ou reservada no catálogo: $nome"
        }
        $ambiente[$nome] = $valor
    }
    $dadosEsperados = $save
    if ($ReceitaXeFG -and $Item.id -cin 'fg-nativo','fg-streamline') {
        $pastaFg = if ($Item.id -ceq 'fg-nativo') { 'fg-anr' } else { $Item.id }
        $dadosEsperados = Join-Path $PSScriptRoot "fg\$pastaFg\data"
    }
    if ($ambiente['LARP_DATA_DIR'] -ine $dadosEsperados) { throw "LARP_DATA_DIR deve apontar para $dadosEsperados" }
    $budget = [string]$Item.streamBudget
    $budgetOficial = if ($Item.Contains('budgetDoOptions')) { $Item.budgetDoOptions -eq $true } else { $Item.lerOptionsIni -eq $true }
    $taxaOficial = if ($Item.Contains('taxaDoOptions')) { $Item.taxaDoOptions -eq $true } else { $Item.lerOptionsIni -eq $true }
    if ($budgetOficial -or $taxaOficial) {
        $opcoes = Ler-OpcoesOficiais
        if ($taxaOficial) { $ambiente['LARP_FRAME_RATE'] = $opcoes.frame_rate }
        if ($budgetOficial) { $budget = $opcoes.stream_budget }
    }
    if ($budget -cnotmatch '^(?:default|[1-9][0-9]{0,6})$') { throw 'streamBudget deve ser default ou um inteiro positivo em MiB.' }
    $cache = $cacheComum
    if ($Item.LARP_CACHE_DIR) {
        if (![IO.Path]::IsPathFullyQualified([string]$Item.LARP_CACHE_DIR)) { throw 'LARP_CACHE_DIR deve ser absoluto.' }
        $cache = [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath($Item.LARP_CACHE_DIR))
        if ($cache -ieq [IO.Path]::GetPathRoot($cache) -or $cache -ieq $save -or
            $cache.StartsWith("$save\", [StringComparison]::OrdinalIgnoreCase) -or
            $save.StartsWith("$cache\", [StringComparison]::OrdinalIgnoreCase)) { throw 'O cache e a pasta do save precisam ser independentes.' }
    }
    $privado = $cache -ine $cacheComum
    $ambiente['LARP_CACHE_DIR'] = $cache
    $receitaFg = if ($ReceitaXeFG) { $ReceitaXeFG } else { $ReceitaAnr }
    if ($receitaFg) {
        foreach ($variavel in $receitaFg.Ambiente.GetEnumerator()) {
            if ($variavel.Key -eq 'LARP_SHADER_REPLACE' -and $ambiente.ContainsKey($variavel.Key)) { continue }
            $ambiente[$variavel.Key] = $variavel.Value
        }
    }
    $identidadeEnv = @{}
    foreach ($nome in $ambiente.Keys) {
        if ($nome -cnotin $somenteExecucao -and $nome -cnotmatch '^LARP_(PRELOAD|LOG)_') {
            $identidadeEnv[$nome] = $ambiente[$nome]
        }
    }
    $hashEnv = Hash-Ambiente $identidadeEnv
    $sha = $Item.sha256.ToUpperInvariant()
    $jogo = (Get-Content -LiteralPath (Join-Path $instancia 'game-dir.txt') -TotalCount 1).Trim()
    $titulo = Join-Path $jogo 'game_scarlett_master.exe'
    $argumentos = @('run', ('"' + $titulo + '"'), '--execute', '--console', $Item.console)
    if ($budget -cne 'default') { $argumentos += @('--stream-budget', $budget) }
    $argumentos += @('--','-skipToIIS')
    [pscustomobject]@{ Item=$Item; Exe=$exe; SHA=$sha; Ambiente=$ambiente; HashAmbiente=$hashEnv; Chave="$sha-$hashEnv"
        Cache=$cache; Privado=$privado; Jogo=$jogo; Titulo=$titulo; Argumentos=$argumentos; Budget=$budget; Anr=[bool]$ReceitaAnr
        Intel=[bool]$ReceitaXeFG; XeFG=[bool]$ambiente['LARP_XESS_FG']
        Armazem=$(if ($receitaFg) { $receitaFg.Armazem } else { $armazem }) }
}

function Resolver-Manifestos($Versao) {
    $pipelines = Join-Path $Versao.Cache 'pipelines'
    Confirmar-Caminho $pipelines
    $dirs = @(if (Test-Path -LiteralPath $pipelines -PathType Container) {
        Get-ChildItem -LiteralPath $pipelines -Directory -Filter 'blobs-*' | Where-Object Name -NotMatch '(?:^|-)pix$'
    })
    if ($dirs.Count -gt 1) { throw "Mais de uma pasta de blobs sem PIX em $pipelines" }
    if (!$dirs.Count) { return [pscustomobject]@{Ativo=$null; Arquivo=$null} }
    $blob = $dirs[0].FullName
    $ativo = Join-Path $blob 'warm-manifest-v1.bin'
    $store = if ($Versao.Armazem) { $Versao.Armazem } else { $armazem }
    $arquivo = Join-Path (Join-Path $store (Hash-Texto $blob)) "$($Versao.Chave).bin"
    Confirmar-Caminho $ativo
    Confirmar-Caminho $arquivo
    [pscustomobject]@{Ativo=$ativo; Arquivo=$arquivo}
}

function Ler-Manifesto([string]$Caminho) {
    if (!$Caminho -or !(Test-Path -LiteralPath $Caminho -PathType Leaf)) { return }
    Confirmar-Caminho $Caminho
    $file = [IO.File]::Open($Caminho, 'Open', 'Read', 'Read')
    try {
        $cabecalho = [byte[]]::new(40)
        if ($file.Length -lt 72 -or ($file.Length - 40) % 32 -ne 0 -or
            $file.Read($cabecalho, 0, 40) -ne 40 -or [Text.Encoding]::ASCII.GetString($cabecalho, 0, 8) -cne 'VICMAN01') {
            throw "Manifesto inválido: $Caminho"
        }
        $file.Position = 0
        [pscustomobject]@{ Identidade=[Convert]::ToHexString($cabecalho, 8, 32); SHA=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($file)) }
    } finally { $file.Dispose() }
}

function Copiar-Atomico([string]$Origem, [string]$Destino) {
    Confirmar-Caminho $Destino
    $tmp = "$Destino.$([Guid]::NewGuid().ToString('N')).tmp"
    try {
        [IO.File]::Copy($Origem, $tmp, $false)
        [IO.File]::Move($tmp, $Destino, $true)
    } finally { [IO.File]::Delete($tmp) }
}

function Novo-PlanoManifestosFg([string]$Cache, [string]$Store, [string]$Chave) {
    Confirmar-Caminho $Store
    [pscustomobject]@{
        Pipelines=(Join-Path $Cache 'pipelines'); Store=$Store; Chave=$Chave
        Anteriores=@{}; Aberto=$false
    }
}

function Listar-ManifestosFg($Plano) {
    Confirmar-Caminho $Plano.Pipelines
    if (!(Test-Path -LiteralPath $Plano.Pipelines -PathType Container)) { return }
    foreach ($blob in Get-ChildItem -LiteralPath $Plano.Pipelines -Directory -Filter 'blobs-*') {
        $ativo = Join-Path $blob.FullName 'warm-manifest-v1.bin'
        $armazemBlob = Join-Path $Plano.Store (Hash-Texto $blob.FullName)
        $arquivo = Join-Path $armazemBlob "$($Plano.Chave).bin"
        Confirmar-Caminho $ativo
        Confirmar-Caminho $arquivo
        [pscustomobject]@{Ativo=$ativo; Arquivo=$arquivo}
    }
}

function Abrir-ManifestosFg($Plano) {
    $caminhos = @(Listar-ManifestosFg $Plano)
    foreach ($m in $caminhos) {
        if (!(Test-Path -LiteralPath $m.Ativo -PathType Leaf)) { continue }
        $backup = "$($m.Arquivo).anterior-$([guid]::NewGuid().ToString('N'))"
        $null = [IO.Directory]::CreateDirectory((Split-Path -Parent $backup))
        Copiar-Atomico $m.Ativo $backup
        $Plano.Anteriores[$m.Ativo] = $backup
        Write-Host "Manifesto anterior preservado em $backup"
    }
    $Plano.Aberto = $true
    foreach ($m in $caminhos) {
        if (Ler-Manifesto $m.Arquivo) {
            Copiar-Atomico $m.Arquivo $m.Ativo
        } else {
            [IO.File]::Delete($m.Ativo)
        }
    }
}

function Guardar-ManifestosFg($Plano) {
    $gravou = $false
    foreach ($m in Listar-ManifestosFg $Plano) {
        $resultado = Ler-Manifesto $m.Ativo
        if (!$resultado) { continue }
        $arquivo = Ler-Manifesto $m.Arquivo
        if ($arquivo -and $arquivo.SHA -eq $resultado.SHA) { continue }
        $null = [IO.Directory]::CreateDirectory((Split-Path -Parent $m.Arquivo))
        Copiar-Atomico $m.Ativo $m.Arquivo
        $gravou = $true
        Write-Host "Manifesto da variante guardado em $($m.Arquivo)"
    }
    $gravou
}

function Restaurar-ManifestosFg($Plano) {
    if ($Plano.Aberto) {
        foreach ($m in Listar-ManifestosFg $Plano) {
            $backup = $Plano.Anteriores[$m.Ativo]
            if ($backup) {
                Copiar-Atomico $backup $m.Ativo
                if ((Hash-Arquivo $m.Ativo) -ne (Hash-Arquivo $backup)) {
                    throw "A restauração do manifesto divergiu. Trava preservada. Cópia em $backup"
                }
            } else {
                [IO.File]::Delete($m.Ativo)
            }
        }
    }
    foreach ($backup in $Plano.Anteriores.Values) { [IO.File]::Delete($backup) }
    $Plano.Aberto = $false
}

function Criar-Marcador([string]$Caminho, [string]$Mensagem) {
    $arquivo = [IO.File]::Open($Caminho, 'CreateNew', 'Write', 'Read')
    try {
        $bytes = [Text.Encoding]::UTF8.GetBytes($Mensagem)
        $arquivo.Write($bytes)
    } finally { $arquivo.Dispose() }
}

function Remover-MarcadorProprio([string]$Caminho, [string]$Mensagem) {
    if ((Test-Path -LiteralPath $Caminho -PathType Leaf) -and
        [IO.File]::ReadAllText($Caminho) -ceq $Mensagem) { [IO.File]::Delete($Caminho) }
}

function Confirmar-PCDisponivel {
    $ocupados = @(Get-Process -Name $pesados -ErrorAction SilentlyContinue)
    if ($ocupados.Count) { throw "Processos pesados em execução: $($ocupados.ProcessName -join ', ')." }
}

function Entrar-Trava([string]$Dono, [bool]$Esperar) {
    Confirmar-Caminho $orq
    while ($true) {
        try { Criar-Marcador $trava $Dono; return }
        catch [IO.IOException] {
            if (!$Esperar -or !(Test-Path -LiteralPath $trava)) { throw "Trava pesada indisponível: $trava" }
            $atual = Get-Content -LiteralPath $trava -Raw -ErrorAction SilentlyContinue
            if ($atual -match 'pid=(\d+)' -and !(Get-Process -Id $Matches[1] -ErrorAction SilentlyContinue)) {
                throw "Trava pesada órfã: $trava"
            }
            Write-Host 'Aguardando o trabalho atual da fila.'
            Start-Sleep -Seconds 5
        }
    }
}

function Inventario-Saves {
    Confirmar-Caminho $save
    Confirmar-Arvore $save
    Get-ChildItem -LiteralPath $save -Recurse -Force -File | Sort-Object FullName | ForEach-Object {
        [pscustomobject]@{Caminho=[IO.Path]::GetRelativePath($save,$_.FullName); Bytes=$_.Length
            UTC=$_.LastWriteTimeUtc.ToString('o'); SHA256=(Hash-Arquivo $_.FullName)}
    }
}

function Fazer-Backup([ValidateSet('ciclo1','sant-vi-next')][string]$Prefixo = 'ciclo1') {
    $antes = @(Inventario-Saves)
    if (!$antes.Count) { throw "Nenhum arquivo para copiar em $save" }
    Confirmar-Caminho $backups
    $null = [IO.Directory]::CreateDirectory($backups)
    $destino = Join-Path $backups ("{0}-{1}-{2}" -f $Prefixo, [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss-fff'), $PID)
    $temporario = "$destino.partial"
    $null = New-Item -ItemType Directory -Path $temporario
    foreach ($item in Get-ChildItem -LiteralPath $save -Force) {
        Copy-Item -LiteralPath $item.FullName -Destination $temporario -Recurse -Force
    }
    foreach ($item in $antes) {
        if ((Hash-Arquivo (Join-Path $temporario $item.Caminho)) -ne $item.SHA256) { throw "Cópia divergente: $($item.Caminho)" }
    }
    $depois = @(Inventario-Saves)
    if (!$depois.Count -or (Compare-Object $antes $depois -Property Caminho,Bytes,UTC,SHA256)) { throw 'Os saves mudaram durante o backup.' }
    [IO.Directory]::Move($temporario, $destino)
    $parent = (Resolve-Path -LiteralPath $backups).ProviderPath
    Get-ChildItem -LiteralPath $parent -Force -Directory | Where-Object Name -Match ('^' + $Prefixo + '-\d{8}-\d{6}-\d{3}-\d+$') |
        Sort-Object Name -Descending | Select-Object -Skip 5 | ForEach-Object {
            $resolvido = (Resolve-Path -LiteralPath $_.FullName).ProviderPath
            if ([IO.Path]::GetDirectoryName($resolvido) -ine $parent) { throw "Backup fora do destino: $resolvido" }
            Confirmar-Caminho $resolvido
            Confirmar-Arvore $resolvido
            Remove-Item -LiteralPath $resolvido -Recurse -Force
        }
    Write-Host "Backup conferido: $destino"
}

function Obter-TipoSessao($Pasta) {
    foreach ($nome in 'sessao-resultado.json','config.json') {
        $metadata = Join-Path $Pasta.FullName $nome
        if (Test-Path -LiteralPath $metadata -PathType Leaf) {
            $config = Get-Content -LiteralPath $metadata -Raw | ConvertFrom-Json
            if ($config.modo) { return $config.modo }
        }
    }
    if (Test-Path -LiteralPath (Join-Path $Pasta.FullName 'preload-verificacao.json')) { return 'preload' }
    'possivel-partida'
}

function Ultima-Sessao($Item) {
    $sessoesVersao = Join-Path $sessoes $Item.id
    $pastas = @(if (Test-Path -LiteralPath $sessoesVersao) { Get-ChildItem -LiteralPath $sessoesVersao -Directory })
    if ($Item.logsAnteriores) {
        $base = Join-Path $raiz 'medicoes'
        $pastas += @(Get-ChildItem -LiteralPath $base -Directory -Filter $Item.logsAnteriores)
    }
    $comLogs = @($pastas | Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'play.log') } | Sort-Object LastWriteTime -Descending)
    $partida = $comLogs | Where-Object { (Obter-TipoSessao $_) -in 'partida','possivel-partida' } | Select-Object -First 1
    if ($partida) { $partida } elseif ($comLogs.Count) { $comLogs[0] }
}

function Ler-ResumoSessao($Pasta) {
    if (!$Pasta) { return [pscustomobject]@{Data='Sem sessão'; FPS='—'; Pior='—'; Desfecho='Sem registro'; Fonte=''} }
    $frames = [Collections.Generic.List[double]]::new()
    $janelas = [Collections.Generic.List[double]]::new()
    $maximo = 0.0
    $fechou = $false
    $crash = $null
    $codigo = $null
    $cultura = [Globalization.CultureInfo]::InvariantCulture
    $tipo = Obter-TipoSessao $Pasta
    foreach ($arquivo in 'play.log','play.log.err') {
        $caminho = Join-Path $Pasta.FullName $arquivo
        if (!(Test-Path -LiteralPath $caminho -PathType Leaf)) { continue }
        # FileShare.ReadWrite permite inspecionar o log de uma sessão ainda em execução.
        $leitura = [IO.StreamReader]::new([IO.File]::Open($caminho,'Open','Read','ReadWrite'))
        try {
            while ($null -ne ($linha = $leitura.ReadLine())) {
                $linha = $linha -replace '\x1b\[[0-?]*[ -/]*[@-~]',''
                if ($linha -match '\b(?:frame_time_ms|frametime_ms)=(\d+(?:\.\d+)?)\b') {
                    $tempo = [double]::Parse($Matches[1],$cultura)
                    if ($tempo -gt 0) { $frames.Add($tempo) }
                }
                if ($linha -match 'times between presents over \d+ frames: .*?\bmedian (\d+(?:\.\d+)?),.*?\blongest (\d+(?:\.\d+)?)') {
                    $tempo = [double]::Parse($Matches[1],$cultura)
                    if ($tempo -gt 0) { $janelas.Add($tempo) }
                    $maximo = [Math]::Max($maximo,[double]::Parse($Matches[2],$cultura))
                }
                if ($linha -match '\b(0xC0000005|0xC0000409|0xC000001D)\b') { $crash = $Matches[1].ToUpperInvariant() }
                elseif (!$crash -and $linha -match '\bfatal runtime error\b|thread .+ panicked at|unhandled exception') { $crash = 'Exceção fatal' }
                if ($linha -match 'window closed|title: ending|title exited with 0\b') { $fechou = $true }
            }
        } finally { $leitura.Dispose() }
    }
    foreach ($nome in 'sessao-resultado.json','config.json') {
        $metadata = Join-Path $Pasta.FullName $nome
        if (Test-Path -LiteralPath $metadata) {
            $config = Get-Content -LiteralPath $metadata -Raw | ConvertFrom-Json
            if ($null -ne $config.codigo_de_saida) { $codigo = $config.codigo_de_saida; break }
        }
    }
    if ($null -ne $codigo -and $codigo -lt 0 -and !$crash) { $crash = '0x{0:X8}' -f [int]$codigo }
    $desfecho = if ($crash) { "Crash · $crash" }
        elseif ($codigo -ne $null -and $codigo -ne 0) { "Saída com erro ($codigo)" }
        elseif ($tipo -eq 'preload') { 'Aquecimento' }
        elseif ($fechou -or $codigo -eq 0) { 'Encerrou normalmente' }
        else { 'Fim sem confirmação' }
    $fps = $pior = '—'
    $fonte = ''
    if ($tipo -ne 'preload') {
        $amostras = if ($frames.Count) { @($frames | Sort-Object) } else { @($janelas | Sort-Object) }
        if ($amostras.Count) {
            $meio = [int][Math]::Floor($amostras.Count / 2)
            $mediana = 1000 / $amostras[$meio]
            if ($amostras.Count % 2 -eq 0) { $mediana = ($mediana + 1000 / $amostras[$meio-1]) / 2 }
            $fps = '{0:N1} FPS' -f $mediana
            $fonte = if ($frames.Count) { 'FPS mediano por quadro' } else { 'Estimativa por janelas do log' }
            if ($frames.Count) { $maximo = [Math]::Max($maximo,$amostras[-1]) }
        }
        if ($maximo -gt 0) { $pior = '{0:N1} ms' -f $maximo }
    }
    [pscustomobject]@{Data=$Pasta.LastWriteTime.ToString('dd/MM HH:mm'); FPS=$fps; Pior=$pior; Desfecho=$desfecho; Fonte=$fonte}
}

function Resumo-Sessao($Pasta) {
    $resumo = Ler-ResumoSessao $Pasta
    "$($resumo.Data) · $($resumo.FPS) · pior quadro $($resumo.Pior) · $($resumo.Desfecho)"
}

function Escrever-Etapa([string]$Id, [string]$Situacao, [string]$Texto) {
    Write-Host "[etapa:$Id|$Situacao] $Texto"
}
function Confirmar-Prerequisitos($Versao, [bool]$SomenteLeitura) {
    if (Test-Path -LiteralPath $alerta) { throw "A vigia bloqueou a execução: $alerta" }
    if (!(Test-Path -LiteralPath (Join-Path $evidencias 'validacao-liberada.json') -PathType Leaf)) {
        throw 'Validação do ambiente pendente.'
    }
    if ($Versao.Jogo -ine 'C:\Users\joaop\Projetos\Sant-VI\gta-6\GTA6.Xbox.v1.0.2.1' -or
        !(Test-Path -LiteralPath $Versao.Titulo -PathType Leaf)) { throw 'game-dir.txt diverge da pasta do jogo monitorada.' }
    if ($Versao.Ambiente['LARP_PIPELINE_CACHE_DIR'] -or ([string]$Versao.Ambiente['LARP_KEEP_GRAPHICS_PIPELINES']).Trim() -eq '1') {
        throw 'Cache externo de pipelines ou retenção integral em LARP_* é incompatível com o procedimento validado.'
    }
    if ($env:DARNER_DISPLAY_MODE) { throw 'Remova DARNER_DISPLAY_MODE do ambiente antes de abrir.' }
    foreach ($mods in (Join-Path $instancia 'mods'), (Join-Path $instancia 'bin\mods'),
        (Join-Path (Split-Path -Parent $Versao.Exe) 'mods'), (Join-Path $env:LOCALAPPDATA 'larp\mods') | Select-Object -Unique) {
        if ((Test-Path -LiteralPath $mods) -and (Get-ChildItem -LiteralPath $mods -File -Force | Where-Object Extension -in '.dll','.asi')) {
            throw "Mod não previsto em $mods"
        }
    }
    $settingsIni = Join-Path $Versao.Ambiente['LARP_DATA_DIR'] '7952987A\settings.ini'
    Confirmar-Caminho $settingsIni
    foreach ($linha in Get-Content -LiteralPath $settingsIni) {
        if (($linha -replace '[;#].*$', '').Trim() -match '^(pipeline_cache_dir|keep_graphics_pipelines)\s*=\s*(.*)$') {
            $nome = $Matches[1]
            $valor = $Matches[2].Trim().Trim('"').Trim()
            if (($nome -eq 'pipeline_cache_dir' -and $valor -notin 'default','') -or ($nome -eq 'keep_graphics_pipelines' -and $valor -eq 'on')) {
                throw "Opção incompatível com o cache em settings.ini: $linha"
            }
        }
    }
    if ($SomenteLeitura) { return }
    . (Join-Path $ferramentas 'coleta.ps1')
    Assert-C2StandardUser
    $audio = & python.exe -I (Join-Path $ferramentas 'wasapi.py')
    if ($LASTEXITCODE -ne 0 -or [int]$audio -lt 1) { throw 'Conecte o fone e confira a saída de áudio no Windows.' }
}

function Ler-Candidato($Versao, $Caminhos) {
    if (!$Caminhos.Ativo) { return }
    $referencia = Ler-Manifesto $Caminhos.Arquivo
    $identidade = $Versao.Item.manifestoIdentidade
    if ($referencia -and $identidade -and $referencia.Identidade -ne $identidade) {
        throw 'A identidade do manifesto no armazém diverge de versoes.json.'
    }
    if (!$Versao.Privado -or $Versao.Anr) { return $referencia }
    $ativo = Ler-Manifesto $Caminhos.Ativo
    $esperada = if ($referencia) { $referencia.Identidade } elseif ($identidade) { $identidade }
    if ($ativo -and $esperada -and $ativo.Identidade -eq $esperada) { $ativo }
}

function Mostrar-Plano($Versao, [string]$ShaAtual) {
    Write-Host "MODO SECO · $($Versao.Item.nome)"
    Write-Host "Executável: $($Versao.Exe)"
    Write-Host "SHA esperado: $($Versao.SHA)"
    Write-Host "SHA atual:    $ShaAtual"
    if ($ShaAtual -ne $Versao.SHA) { throw 'SHA do executável ausente ou divergente.' }
    $m = Resolver-Manifestos $Versao
    $candidato = Ler-Candidato $Versao $m
    $original = Ler-Manifesto $mestre
    if ($Versao.Anr -or $Versao.Intel) { Write-Host ('Comando: "{0}" {1}' -f $Versao.Exe, ($Versao.Argumentos -join ' ')) }
    else { Write-Host "Comando: larp.exe $($Versao.Argumentos -join ' ')" }
    Write-Host "Ambiente: $($Versao.HashAmbiente)"
    foreach ($nome in $Versao.Ambiente.Keys | Sort-Object) { Write-Host "  $nome=$($Versao.Ambiente[$nome])" }
    Write-Host "Aquecimento: $(if ($candidato) {'manifesto encontrado'} else {'precisa aquecer'})"
    Write-Host "Armazém: $($m.Arquivo)"
    Write-Host "Ativo: $($m.Ativo)"
    Write-Host "Mestre do João: $($original.SHA)"
    Write-Host "Partida mantém a fila pausada em $pausa e espera a trava $trava."
    Write-Host 'Aquecimento exige PC livre e usa pausa temporária própria. A trava de arquivamento aparece apenas no painel.'
    Write-Host "Backup: copia $save para $backups e mantém os cinco mais recentes."
    Write-Host "settings.ini: $ini | SHA-256 $(Hash-Arquivo $ini)"
    Write-Host "Fila pausada: $(if (Test-Path -LiteralPath $pausa) {'sim'} else {'não'}) · trava pesada: $(if (Test-Path -LiteralPath $trava) {'presente'} else {'livre'})"
    $ocupados = @(Get-Process -Name $pesados -ErrorAction SilentlyContinue)
    if ($ocupados.Count) { Write-Host "Processos pesados atuais: $($ocupados.ProcessName -join ', ')" }
    if ($Versao.Intel) { Write-Host 'XeSS usa o cache da versão e um manifesto próprio.' }
    elseif ($Versao.Anr) { Write-Host 'ANR compartilha o cache da versão base e arquiva o manifesto pela identidade da variante.' }
    elseif ($Versao.Privado) { Write-Host 'Cache próprio: o manifesto ativo permanece no próprio cache.' }
    else { Write-Host 'Cache comum: instala o candidato, arquiva o resultado e devolve o mestre com SHA conferido.' }
    Write-Host 'Aquecimento: LARP_PRELOAD=1, inventário SHA-256 de saves antes/depois e prova por contadores.'
    Confirmar-Prerequisitos $Versao $true
    Escrever-Etapa manifesto $(if ($candidato) {'ok'} else {'aviso'}) $(if ($candidato) {'Manifesto da versão localizado.'} else {'A identidade selecionada precisa aquecer.'})
    Escrever-Etapa backup plano 'Criaria uma cópia conferida do save.'
    Escrever-Etapa abrir plano 'Comando e pasta do jogo conferidos.'
    Escrever-Etapa jogar plano 'Etapa reservada à partida.'
    Escrever-Etapa restaurar plano 'Devolveria o manifesto mestre com conferência SHA-256 em cache compartilhado.'
}

function Executar-Passagem($Versao, [string]$Pasta, [bool]$Preload, [string]$JanelaPausa) {
    $temp = $Versao.Temporarios ?? (Join-Path $instancia 'logs\ngx')
    Confirmar-Caminho $temp
    $null = [IO.Directory]::CreateDirectory($temp)
    $ambiente = @{TEMP=$temp; TMP=$temp}
    $prefixos = if ($Versao.DiretorioTrabalho) { '^(LARP_|VKD3D_|CLANCY_|DARNER_|SANT_|F3_)' } else { '^(LARP_|VKD3D_)' }
    foreach ($itemEnv in Get-ChildItem Env: | Where-Object Name -Match $prefixos) { $ambiente[$itemEnv.Name] = $null }
    foreach ($itemEnv in $Versao.Ambiente.GetEnumerator()) { $ambiente[$itemEnv.Key] = $itemEnv.Value }
    if ($Preload) { $ambiente['LARP_PRELOAD'] = '1' }
    Confirmar-PCDisponivel
    $stdout = Join-Path $Pasta 'play.log'
    $stderr = "$stdout.err"
    $inicio = @{FilePath=$Versao.Exe; ArgumentList=$Versao.Argumentos; Environment=$ambiente; WorkingDirectory=($Versao.DiretorioTrabalho ?? $instancia)
        NoNewWindow=$true; PassThru=$true; RedirectStandardOutput=$stdout; RedirectStandardError=$stderr}
    $processo = $null
    try {
        Escrever-Etapa abrir ativo 'Iniciando o runtime.'
        if (!$Preload -and !$Versao.GaleriaIsolada) { Sincronizar-Galeria }
        $processo = Start-Process @inicio
        $null = $processo.Handle
        Escrever-Etapa abrir ok 'Runtime iniciado.'
        Escrever-Etapa jogar ativo $(if ($Preload) {'Aquecimento em andamento.'} else {'Partida em andamento.'})
        Write-Host "Runtime iniciado · PID $($processo.Id) · $Pasta"
        if ($Preload) {
            $limite = [DateTime]::UtcNow.AddMinutes(75)
            while (!$processo.WaitForExit(1000)) {
                if ([DateTime]::UtcNow -ge $limite -or !(Test-Path -LiteralPath $pausa) -or
                    [IO.File]::ReadAllText($pausa) -cne $JanelaPausa -or (Test-Path -LiteralPath $alerta)) {
                    $processo.Refresh()
                    [LancadorJanela]::Fechar($processo.MainWindowHandle)
                    if (!$processo.WaitForExit(60000)) { $processo.Kill(); $processo.WaitForExit() }
                    throw 'Aquecimento interrompido por alteração da pausa, pela vigia ou pelo limite de 75 minutos.'
                }
            }
        } else {
            $processo.WaitForExit()
            if (!$Versao.GaleriaIsolada) { Sincronizar-Galeria }
        }
        $estagioAnr = $null
        if ($Versao.Anr -and !$Preload) {
            $estagioAnr = 'ANR solicitado. A sessão terminou sem confirmação de interpolação.'
            foreach ($arquivoLog in $stdout,$stderr) {
                foreach ($registro in [IO.File]::ReadLines($arquivoLog)) {
                    $estadoAnr = Ler-EstadoAnr $registro
                    if ($estadoAnr) { $estagioAnr = $estadoAnr }
                }
            }
            Escrever-Etapa jogar ativo $estagioAnr
            Write-Host "INFO $estagioAnr"
        }
        if ($Versao.XeFG -and !$Preload) {
            $estagioAnr = 'XeFG solicitado. A sessão terminou sem confirmação de quadros gerados.'
            foreach ($arquivoLog in $stdout,$stderr) {
                foreach ($registro in [IO.File]::ReadLines($arquivoLog)) {
                    $estado = Ler-EstadoIntelXeFG $registro
                    if ($estado) { $estagioAnr = $estado }
                }
            }
            Write-Host "INFO $estagioAnr"
        }
        if ($processo.ExitCode -ne 0) { throw "O runtime terminou com código $($processo.ExitCode). Consulte $stderr" }
        Escrever-Etapa jogar ok $(if ($estagioAnr) { $estagioAnr } else { 'Runtime encerrado.' })
    } finally {
        if ($processo) {
            $processo.WaitForExit()
            try {
                [ordered]@{modo=$(if ($Preload) {'preload'} else {'partida'}); codigo_de_saida=$processo.ExitCode} |
                    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $Pasta 'sessao-resultado.json') -Encoding utf8
            } catch { Write-Warning "Não foi possível registrar a saída do runtime. $_" }
            $processo.Dispose()
        }
    }
    $stderr
}

function Ler-Prova([string]$Log, $Versao, [int]$Passagem) {
    $carregou = $false
    $linha = $null
    foreach ($entrada in [IO.File]::ReadLines($Log)) {
        $texto = $entrada -replace '\x1b\[[0-?]*[ -/]*[@-~]',''
        if ($texto.Contains('pipeline warm manifest: loaded')) { $carregou = $true }
        if ($texto.Contains('every queued one is made')) { $linha = $texto }
    }
    if ($linha -notmatch 'manifest_skipped=(\d+).*?shader_cache_misses=(\d+)') {
        throw "Contadores do aquecimento ausentes: $Log"
    }
    [ordered]@{
        manifesto_chave=$Versao.Chave; budget=$Versao.Budget; console=$Versao.Item.console; passagem=$Passagem
        manifest_skipped=[long]$Matches[1]; shader_cache_misses=[long]$Matches[2]; carregou=$carregou; linha=$linha
    }
}

function Executar-Versao($Versao, [string]$Modo, [switch]$UmaPassagem) {
    $preload = $Modo -eq 'preload'
    $dono = "owner=lancador-$($Versao.Item.id) pid=$PID desde $(Get-Date -Format o)"
    $pedido = "pausa pedida pelo João em $(Get-Date -Format o) ($($Versao.Item.nome))"
    $criouPausa = $trancou = $restaurar = $manterTrava = $false
    $vigia = $null
    $manifestosFg = $null
    $protecao = [Collections.Generic.List[IO.FileStream]]::new()
    if (!$preload -and $Versao.Item.partidaLiberada -eq $false) { throw 'A partida está bloqueada para esta versão no catálogo.' }
    Confirmar-Prerequisitos $Versao $false
    if ($preload) {
        if ((Test-Path -LiteralPath $pausa) -or (Test-Path -LiteralPath $trava)) { throw 'Aquecimento adiado: a fila já está pausada ou a trava pesada está em uso.' }
        Confirmar-PCDisponivel
    }
    try {
        Confirmar-Caminho $pausa
        if (!(Test-Path -LiteralPath $pausa)) {
            try { Criar-Marcador $pausa $pedido; $criouPausa = $true }
            catch [IO.IOException] {
                if ($preload -or !(Test-Path -LiteralPath $pausa)) { throw }
            }
        }
        if ($preload -and !$criouPausa) { throw 'Outra operação pausou a fila antes do aquecimento.' }
        Entrar-Trava $dono (!$preload)
        $trancou = $true
        Confirmar-PCDisponivel
        if ((Hash-Arquivo $Versao.Exe) -ne $Versao.SHA) { throw 'O SHA do executável mudou após a checagem inicial.' }
        Confirmar-Prerequisitos $Versao $true
        if ($Versao.Intel -and $Versao.Ambiente['LARP_DATA_DIR'] -ine $save) {
            $dadosIntel = $Versao.Ambiente['LARP_DATA_DIR']
            Confirmar-Arvore $dadosIntel (Join-Path $dadosIntel '7952987A\saves')
            Vincular-SaveComum $dadosIntel
        }
        $m = Resolver-Manifestos $Versao
        $candidato = Ler-Candidato $Versao $m
        if ($UmaPassagem -and !$candidato) { throw 'Uma passagem só pode ser usada para provar um manifesto existente.' }
        if (!$preload -and !$candidato -and !$Versao.Intel) { throw 'Aqueça a identidade atual desta versão antes de jogar.' }
        if (!$Versao.Privado -and !$Versao.Anr -and !$Versao.Intel) {
            if (!$m.Ativo) { throw "O cache compartilhado precisa ter uma pasta de blobs: $($Versao.Cache)" }
            $original = Ler-Manifesto $mestre
            if (!$original) { throw 'O manifesto mestre do João está ausente.' }
        }
        Escrever-Etapa backup ativo 'Copiando e conferindo os saves.'
        Fazer-Backup
        Escrever-Etapa backup ok 'Backup do save conferido.'
        $run = Join-Path (Join-Path $sessoes $Versao.Item.id) "$(Get-Date -Format 'yyyyMMdd-HHmmss-fff')-$PID"
        Confirmar-Caminho $run
        $null = [IO.Directory]::CreateDirectory($run)
        Write-Host "Sessão: $run"
        if ($preload) {
            Confirmar-Arvore $save
            foreach ($itemSave in Get-ChildItem -LiteralPath $save -Recurse -Force -File) {
                $protecao.Add([IO.File]::Open($itemSave.FullName,'Open','Read','Read'))
            }
            $antes = @(Inventario-Saves)
            $antes | Export-Csv -LiteralPath (Join-Path $run 'saves-antes.csv')
            if (!('LancadorJanela' -as [type])) {
                Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class LancadorJanela {
    [DllImport("user32.dll")] static extern bool PostMessageW(IntPtr hwnd, uint msg, UIntPtr wparam, IntPtr lparam);
    public static void Fechar(IntPtr hwnd) {
        if (hwnd != IntPtr.Zero) PostMessageW(hwnd, 0x0112, (UIntPtr)0xF060u, IntPtr.Zero);
    }
}
"@
            }
        }
        Escrever-Etapa manifesto ativo 'Preparando cache e manifesto da versão.'
        Add-Type -LiteralPath (Join-Path $ferramentas 'VigiaJogo.cs')
        $vigia = [VigiaJogo]::new($Versao.Jogo, (Join-Path $run 'eventos-jogo.jsonl'), $alerta)
        if ($Versao.Anr -or $Versao.Intel) {
            $manifestosFg = Novo-PlanoManifestosFg $Versao.Cache $Versao.Armazem $Versao.Chave
            Abrir-ManifestosFg $manifestosFg
        } elseif (!$Versao.Privado) {
            $mestreSessao = Join-Path $run 'manifesto-mestre.bin'
            Copiar-Atomico $mestre $mestreSessao
            if ((Hash-Arquivo $mestreSessao) -ne $original.SHA) { throw 'O mestre mudou durante a preparação.' }
            if ((Test-Path -LiteralPath $m.Ativo) -and (Hash-Arquivo $m.Ativo) -ne $original.SHA) {
                Copiar-Atomico $m.Ativo (Join-Path $run 'manifesto-ativo-anterior.bin')
            }
            $restaurar = $true
            if ($candidato) {
                Copiar-Atomico $m.Arquivo $m.Ativo
                if ((Hash-Arquivo $m.Ativo) -ne $candidato.SHA) { throw 'O manifesto instalado diverge do armazém.' }
            } else { [IO.File]::Delete($m.Ativo) }
        }
        Escrever-Etapa manifesto ok 'Cache preparado.'
        if ($preload) {
            $maxPassagens = if ($UmaPassagem) { 1 } else { 2 }
            for ($passagem = 1; $passagem -le $maxPassagens; $passagem++) {
                if ([IO.File]::ReadAllText($pausa) -cne $pedido) { throw 'A pausa da sessão mudou antes do aquecimento.' }
                if ($passagem -gt 1) {
                    $anterior = Join-Path $run 'primeira-passagem'
                    $null = [IO.Directory]::CreateDirectory($anterior)
                    foreach ($nome in 'play.log','play.log.err','preload-verificacao.json') {
                        [IO.File]::Move((Join-Path $run $nome), (Join-Path $anterior $nome))
                    }
                }
                Write-Host "Aquecimento · passagem $passagem de $maxPassagens"
                $manifestoAntes = Ler-Manifesto $m.Ativo
                $prova = $null
                try {
                    $log = Executar-Passagem $Versao $run $true $pedido
                    $prova = Ler-Prova $log $Versao $passagem
                } finally {
                    $depois = @(Inventario-Saves)
                    $depois | Export-Csv -LiteralPath (Join-Path $run 'saves-depois.csv')
                    $delta = @(Compare-Object $antes $depois -Property Caminho,Bytes,UTC,SHA256)
                    if ($prova) {
                        $prova.saves_intactos = !$delta.Count
                        $prova | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $run 'preload-verificacao.json') -Encoding utf8
                    }
                    if ($delta.Count) {
                        $delta | Export-Csv -LiteralPath (Join-Path $run 'saves-divergencias.csv')
                        throw 'O inventário dos saves mudou. Consulte saves-divergencias.csv.'
                    }
                    Write-Host "Saves intactos: $($antes.Count) arquivos conferidos por SHA-256."
                }
                if (Test-Path -LiteralPath $alerta) { throw "Vigia detectou alterações: $alerta" }
                $depoisCache = Resolver-Manifestos $Versao
                if ($m.Ativo -and $depoisCache.Ativo -ne $m.Ativo) { throw 'A pasta de blobs mudou durante o aquecimento.' }
                $m = $depoisCache
                $resultado = Ler-Manifesto $m.Ativo
                if (!$resultado -or ($Versao.Item.manifestoIdentidade -and $resultado.Identidade -ne $Versao.Item.manifestoIdentidade)) {
                    throw 'O aquecimento não produziu um manifesto válido para esta versão.'
                }
                Write-Host "Preload: manifest_skipped=$($prova.manifest_skipped) shader_cache_misses=$($prova.shader_cache_misses)"
                $reuso = $prova.carregou -and $prova.manifest_skipped -gt 0 -and $prova.shader_cache_misses -eq 0 -and
                    $manifestoAntes -and $manifestoAntes.Identidade -eq $resultado.Identidade
                if ($reuso) {
                    $null = [IO.Directory]::CreateDirectory((Split-Path -Parent $m.Arquivo))
                    Copiar-Atomico $m.Ativo $m.Arquivo
                    Write-Host "Manifesto guardado: $($m.Arquivo)"
                    break
                }
                if ($passagem -eq $maxPassagens -or (!$prova.carregou -and $manifestoAntes -and $resultado.SHA -eq $manifestoAntes.SHA)) {
                    throw 'O manifesto não passou na prova de reuso. Consulte preload-verificacao.json.'
                }
                Write-Host 'Passagem de preparação concluída. Conferindo o manifesto que ficou no cache.'
            }
        } else {
            Write-Host 'Partida em andamento. Use Alt+F4 na janela do jogo para encerrar.'
            $log = Executar-Passagem $Versao $run $false ''
            if ($Versao.Intel) {
                Guardar-ManifestosFg $manifestosFg
                return
            }
            $resultado = Ler-Manifesto $m.Ativo
            if (!(Select-String -LiteralPath $log -SimpleMatch 'pipeline warm manifest: loaded' -Quiet) -or
                !$resultado -or $resultado.Identidade -ne $candidato.Identidade) {
                if ($resultado) { Copiar-Atomico $m.Ativo (Join-Path $run 'manifesto-identidade-divergente.bin') }
                throw 'O runtime não confirmou o manifesto da versão. O armazém foi preservado.'
            }
            if (!$Versao.Privado -or $Versao.Anr) { Copiar-Atomico $m.Ativo $m.Arquivo }
        }
    } finally {
        try {
            if ($manifestosFg) {
                $manterTrava = $true
                Restaurar-ManifestosFg $manifestosFg
                $manterTrava = $false
            }
            if ($restaurar) {
                Escrever-Etapa restaurar ativo 'Devolvendo o manifesto mestre.'
                $manterTrava = $true
                Copiar-Atomico $mestreSessao $m.Ativo
                if ((Hash-Arquivo $m.Ativo) -ne $original.SHA) { throw "A devolução do mestre divergiu. Trava preservada; cópia em $mestreSessao" }
                $manterTrava = $false
                Escrever-Etapa restaurar ok 'Manifesto mestre devolvido e conferido.'
                Write-Host "Manifesto mestre devolvido e conferido: $($original.SHA)"
            }
        } catch { throw "Falha ao devolver o manifesto mestre. Trava preservada. $($_.Exception.Message)" }
        finally {
            try {
                foreach ($arquivo in $protecao) { $arquivo.Dispose() }
                if ($vigia) { $vigia.Dispose() }
            } finally {
                if (!$manterTrava) {
                    if ($trancou) { Remover-MarcadorProprio $trava $dono }
                    if ($preload -and $criouPausa) { Remover-MarcadorProprio $pausa $pedido }
                }
            }
        }
    }
    if (Test-Path -LiteralPath $alerta) { throw "Vigia detectou alterações: $alerta" }
}
function Confirmar-EspacoLivre([string]$Caminho, [long]$Minimo) {
    $volume = [IO.DriveInfo]::new([IO.Path]::GetPathRoot([IO.Path]::GetFullPath($Caminho)))
    if ($volume.AvailableFreeSpace -lt $Minimo) {
        $livre = '{0:N1}' -f ($volume.AvailableFreeSpace / 1GB)
        $necessario = '{0:N1}' -f ($Minimo / 1GB)
        throw "Espaço insuficiente em $($volume.Name) (livres $livre GiB; necessários $necessario GiB)."
    }
}
