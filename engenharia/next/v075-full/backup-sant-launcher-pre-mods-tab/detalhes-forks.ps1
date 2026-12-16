function Ler-PacoteLarpCity([string]$Tag, [switch]$Atualizacao) {
    $sufixo = if ($Atualizacao) { 'UPDATE' } else { 'FULL' }
    $plataforma = if ($Tag -ceq 'v1.3.1-rc.3-test1') { 'windows-nvidia' } else { 'windows' }
    $arquivo = "larp-$Tag-$plataforma-$sufixo.zip"
    $url = "https://github.com/$repoLarpCity/releases/expanded_assets/$Tag"
    $res = Invoke-WebRequest $url -UserAgent 'release-inventory' -TimeoutSec 10 -SkipHttpErrorCheck
    if ($res.StatusCode -eq 404) { return }
    if ($res.StatusCode -ne 200) { throw "Lista de arquivos oficiais indisponível (HTTP $($res.StatusCode))." }
    $label = [regex]::Escape("aria-label=`"Copy to clipboard digest for $arquivo`"")
    $digest = [regex]::Match($res.Content, "$label[^>]*\bvalue=`"sha256:([0-9a-f]{64})`"")
    $caminho = "/$repoLarpCity/releases/download/$Tag/$arquivo"
    if ($digest.Success -and $res.Content.Contains("href=`"$caminho`"")) {
        @{ url="https://github.com$caminho"; sha256=$digest.Groups[1].Value; nome=$arquivo; fonte=$url; tag=$Tag }
    }
}

function Ler-ReleaseLarpCity([string]$Tag) {
    $url = "https://github.com/$repoLarpCity/releases/tag/$Tag"
    $res = Invoke-WebRequest $url -UserAgent 'release-inventory' -TimeoutSec 10 -SkipHttpErrorCheck
    if ($res.StatusCode -eq 404) { return @{ release=$false; notas='' } }
    if ($res.StatusCode -ne 200) { throw "Página da release indisponível (HTTP $($res.StatusCode))." }
    $corpo = [regex]::Match($res.Content, '(?s)data-test-selector="body-content"[^>]*>(.*?)</(?:div)\s*>')
    $notas = [Net.WebUtility]::HtmlDecode(($corpo.Groups[1].Value -replace '<[^>]+>', ' '))
    $previa = $res.Content -match '(?s)class="Label Label--warning[^"]*">\s*Pre-release\s*</span>'
    $pacote = Ler-PacoteLarpCity $Tag
    $patch = $null
    if (!$pacote -and $Tag -ceq 'v1.3.1-rc.3-test1') {
        $pacote = Ler-PacoteLarpCity 'v1.3.1-rc.2'
        $patch = Ler-PacoteLarpCity $Tag -Atualizacao
        if (!$patch) { $pacote = $null }
    }
    @{ release=$true; previa=$previa; notas=$notas.Trim(); pacote=$pacote; patch=$patch }
}

function Resumir-Tag([string]$Repo, [string]$Tag, [string]$Notas, $Analise) {
    $assuntos = [ordered]@{
        'desempenho e carregamento'='\bfps\b|performanc|stutter|frame.?time|preload|faster'
        'imagem e apresentação'='flicker|shadow|visual|renderer|render_target|letterbox|borderless'
        'correções de estabilidade'='crash|panic|hang|deadlock'
        'geração de quadros e upscaling'='DLSS|FSR|upscal|streamline|frame.generation'
        'streaming e memória'='streaming|stream.budget|VRAM|memory'
    }
    $autor = @($assuntos.Keys | Where-Object { "$Notas`n$($Analise.changelog -join "`n")" -match $assuntos[$_] })
    $fonte = @($assuntos.Keys | Where-Object { ($Analise.arquivos -join "`n") -match $assuntos[$_] })
    $chave = "$Repo/$Tag"
    $novidades = switch ($chave) {
        'skuza-oss/vodka/v0.4.8' { 'Modo sem bordas com faixas; o diff em relação à v0.4.7 muda a apresentação.' }
        'skuza-oss/vodka/v0.4.9' { 'O lançador do autor distingue pânico interno de falta de memória. Inclui a apresentação sem bordas da v0.4.8.' }
        'larpcity/larp/v1.3.0' { 'Cache de shaders por escopo, correções de crash e de cintilação com geração de quadros; versões estáveis para AMD e Linux também.' }
        'larpcity/larp/v1.3.1-rc.1' { 'Corrige objetos pretos e sombras quadriculadas; FSR FG pode assumir quando DLSS FG é recusado. Avisa quando o orçamento de streaming está baixo.' }
        'larpcity/larp/v1.3.1-rc.2' { 'Traz as correções visuais e de FG da RC1, ativa a mitigação de queda de FPS em GPUs com menos de 10 GB e corrige teclado e mouse.' }
        'larpcity/larp/v1.3.1-rc.3-test1' { 'Fecha o telefone com Ctrl ao dirigir, corrige um crash com 4K/Ultra em RTX 4090/5090 e registra memória comprometida.' }
        default { if ($autor.Count) { "As notas ou o changelog mencionam $($autor -join ', ')." } else { 'Sem descrição específica disponível nas notas ou no changelog.' } }
    }
    $risco = switch ($chave) {
        'larpcity/larp/v1.3.0' { 'O autor informa troca da chave do cache ao sair da série 1.2.x e recompilação de parte dos pipelines.' }
        'larpcity/larp/v1.3.1-rc.1' { 'O autor informa nova tradução e recompilação de pipelines de 711 dos 1.110 programas ao sair da v1.3.0 (NVIDIA).' }
        'larpcity/larp/v1.3.1-rc.2' { 'O clima experimental vem desligado. Segundo o autor, os shaders são iguais aos da RC1, enquanto a v1.3.0 exige recompilação parcial.' }
        'larpcity/larp/v1.3.1-rc.3-test1' { 'Build de teste para NVIDIA. Exige a RC2 como base e troca somente o executável; o autor informa que os shaders são iguais.' }
        default {
            if ($Analise.config) { 'O diff altera CLI ou configuração. Uma instalação isolada usa uma cópia dos dados originais do João.' }
            elseif ($Notas -match 'known issues?|breaking|incompatible|experimental') { 'As notas mencionam limitações, mudanças experimentais ou compatibilidade. Consulte a release antes de trocar.' }
            else { 'Sem quebra específica identificada nas fontes consultadas.' }
        }
    }
    $veredito = switch ($chave) {
        'skuza-oss/vodka/v0.4.8' { 'Vale testar se quiser a apresentação sem bordas com faixas.' }
        'skuza-oss/vodka/v0.4.9' { 'Pode pular se a v0.4.8 já funciona e você dispensa o diagnóstico atualizado.' }
        'larpcity/larp/v1.3.0' { 'Vale testar se quiser uma referência estável oficial.' }
        'larpcity/larp/v1.3.1-rc.1' { 'Pode pular se a RC2 estiver disponível para o seu teste.' }
        'larpcity/larp/v1.3.1-rc.2' { 'Vale testar se aparecerem objetos piscando ou quedas prolongadas de FPS.' }
        'larpcity/larp/v1.3.1-rc.3-test1' { 'Vale testar se o telefone fica preso ao dirigir ou se a RC2 cai em 4K/Ultra.' }
        default { if ($Analise.config) { 'Vale testar se precisar de uma mudança específica e puder manter a versão anterior.' }
            else { 'Pode pular se a versão instalada já atende ao seu uso.' } }
    }
    @{
        novidades=$novidades; riscos=$risco; veredito=$veredito
        riscoAutor=($chave -in 'larpcity/larp/v1.3.0','larpcity/larp/v1.3.1-rc.1','larpcity/larp/v1.3.1-rc.2','larpcity/larp/v1.3.1-rc.3-test1')
        evidencia=$(if ($Analise.arquivos.Count) {
            $top = ($Analise.arquivos | Select-Object -First 4) -join ', '
            "Diff com $($Analise.arquivos.Count) arquivo(s). $top." +
                $(if ($fonte.Count) { " Áreas sugeridas pelo diff: $($fonte -join ', ')." })
        } else { 'Sem diff disponível ou sem arquivos alterados na comparação.' })
    }
}

function Detalhar-Fork($Catalogo, [string]$Id, [string]$Tag) {
    $item = $Catalogo | Where-Object id -CEQ $Id
    $oficial = $Id -ceq 'larpcity-oficial' -or $item.forks.oficial
    if (!$oficial -and !$item.forks) { throw 'Selecione um fork no catálogo.' }
    $repo = if ($oficial) { $repoLarpCity } else { $item.forks.repo }
    $lock = Join-Path $PSScriptRoot 'atualizacoes\consulta.lock'
    Confirmar-Caminho $lock
    $arquivo = [IO.File]::Open($lock, 'OpenOrCreate', 'ReadWrite', 'None')
    try {
        $estado = Ler-EstadoConsulta
        $tags = @($estado.tags[$repo])
        $alvo = $tags | Where-Object { $_.Tag -ceq $Tag } | Select-Object -First 1
        if (!$alvo) { throw 'Tag ausente da consulta local. Consulte novamente.' }
        $existente = $Catalogo | Where-Object { $_.forks.repo -ieq $repo -and $_.forks.tag -ceq $Tag } | Select-Object -First 1
        $tagMovida = $existente -and $existente.commit -cne $alvo.commit
        if ($tagMovida) { $existente = $null }
        $agora = [DateTimeOffset]::UtcNow
        if (!$estado.notas) { $estado.notas = @{} }
        if (!$estado.detalhes) { $estado.detalhes = @{} }
        $origemId = if ($oficial) { 'larpcity-oficial' } else { $Id }
        $chave = "$origemId/$Tag/$($alvo.commit)"
        $cache = $estado.detalhes[$chave]
        if (!$tagMovida -and $oficial -and $cache.formato -eq 3 -and (Converter-HorarioConsulta $cache.validade) -gt $agora -and $cache.instaladaId -ceq $existente.id) {
            return $cache
        }
        $notas = Obter-NotasFork $repo $Tag $estado $agora
        $origem = "https://github.com/$repo/releases/tag/$Tag"
        $resultado = [ordered]@{
            id=$origemId; formato=3; nome=$(if ($oficial) { 'LarpCity oficial' } else { $item.nome })
            atual=$item.forks.tag; nova=$Tag; novoCommit=$alvo.commit; previa=[bool]$alvo.previa; origem=$origem
            instaladaId=$existente.id; bloqueada=$false; limpa=$false; oficial=$oficial; validade=$agora.AddHours(6).ToString('o')
        }
        $analise = @{}
        try {
            if ($oficial) {
                $release = Ler-ReleaseLarpCity $Tag
                if (!$notas) { $notas = $release.notas }
                $resultado.previa = $release.previa ?? $resultado.previa
                $resultado.pacote = $release.pacote
                $resultado.patch = $release.patch
                $resultado.bloqueada = !$release.pacote
                $resultado.compatibilidade = 'isolado'
                $resultado.motivo = if ($release.pacote) { 'A instalação oficial tem cache próprio. A primeira preparação ocorre na instância nova.' }
                    else { 'Sem ZIP oficial Windows NVIDIA com SHA-256 para instalação isolada.' }
                $anterior = $tags | Where-Object {
                    $baseVersao = Converter-VersaoTag $_.Tag
                    $alvoVersao = Converter-VersaoTag $Tag
                    $_.Tag -cne $Tag -and $baseVersao -and $alvoVersao -and
                    ($baseVersao -lt $alvoVersao -or ($baseVersao -eq $alvoVersao -and $_.Tag -clt $Tag)) -and
                    $_.Tag -notmatch '-(?:amd|arc|linux)'
                } | Select-Object -First 1
                if ($anterior) {
                    try {
                        $base = @{ commit=$anterior.commit; forks=@{ repo=$repo; tag=$anterior.Tag } }
                        $analise = Comparar-Fork $base $Tag $notas -SomenteFonte -CommitAlvo $alvo.commit
                        if ($analise.novoCommit -cne $alvo.commit) { throw 'A tag mudou desde a consulta.' }
                    } catch { $estado.tecnico += "$($repo)/$($Tag): $($_.Exception.Message)" }
                }
            } else {
                $analise = Comparar-Fork $item $Tag $notas -CommitAlvo $alvo.commit
                if ($analise.novoCommit -cne $alvo.commit) { throw 'A tag mudou desde a consulta.' }
                $resultado.limpa = [bool]$analise.bloqueada
                $resultado.compatibilidade = if ($resultado.limpa) { 'isolado' } else { $analise.compatibilidade }
                $resultado.motivo = $analise.motivo
            }
        } catch {
            $resultado.bloqueada = $true
            $resultado.motivo = 'Não foi possível verificar esta tag agora. Consulte quando a conexão voltar.'
            $resultado.validade = $agora.ToString('o')
            $estado.tecnico += "$($repo)/$($Tag): $($_.Exception.Message)"
        }
        if ($tagMovida) {
            $resultado.bloqueada = $true
            $resultado.motivo = 'Esta tag passou a apontar para outro commit. A instalação existente pertence à revisão anterior.'
        }
        $resultado.resumo = Resumir-Tag $repo $Tag $notas $analise
        $estado.detalhes[$chave] = $resultado
        Ajustar-ProximaConsulta $estado
        Salvar-EstadoConsulta $estado
        $resultado
    } finally { $arquivo.Dispose() }
}
