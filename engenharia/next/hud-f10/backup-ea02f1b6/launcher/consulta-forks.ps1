$repoLarpCity = 'larpcity/larp'

function Ler-EstadoConsulta {
    $path = Join-Path $PSScriptRoot 'atualizacoes\consulta.json'
    Confirmar-Caminho $path
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        try { return (Get-Content -LiteralPath $path -Raw | ConvertFrom-Json -AsHashtable -DateKind String) }
        catch { return @{} }
    }
    return @{}
}

function Converter-HorarioConsulta($Valor) {
    $data = [DateTimeOffset]::MinValue
    if ($Valor -and [DateTimeOffset]::TryParse([string]$Valor, [ref]$data)) { return $data }
    return [DateTimeOffset]::MinValue
}

function Resolver-LimiteNotas($Cabecalhos, [DateTimeOffset]$Agora) {
    $fim = $Agora
    $segundos = 0L
    if ([long]::TryParse(@($Cabecalhos['X-RateLimit-Reset'])[0], [ref]$segundos) -and $segundos -gt 0 -and $segundos -lt 253402300799) {
        $fim = [DateTimeOffset]::FromUnixTimeSeconds($segundos)
    }
    $retry = @($Cabecalhos['Retry-After'])[0]
    $segundos = 0L
    $data = if ([long]::TryParse($retry, [ref]$segundos) -and $segundos -ge 0 -and $segundos -le 31536000) {
        $Agora.AddSeconds($segundos)
    } else { Converter-HorarioConsulta $retry }
    if ($data -gt $fim) { $fim = $data }
    if ($fim -gt $Agora) { return $fim }
    return $Agora.AddHours(1)
}

function Converter-VersaoTag([string]$Tag) {
    $versao = $null
    if ([version]::TryParse(($Tag -replace '^v' -split '-', 2)[0], [ref]$versao)) { return $versao }
}

function Listar-TagsFork([string]$Repo) {
    if ($Repo -cnotmatch '^[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9][A-Za-z0-9_.-]*$') { throw 'Repositório inválido.' }
    $envAnterior = [Environment]::GetEnvironmentVariable('GIT_TERMINAL_PROMPT','Process')
    try {
        $env:GIT_TERMINAL_PROMPT = '0'
        $linhas = & git -c http.userAgent=release-inventory -c credential.helper= -c http.extraHeader= -c http.lowSpeedLimit=1 -c http.lowSpeedTime=8 ls-remote --tags "https://github.com/$Repo.git" 2>&1
        if ($LASTEXITCODE) { throw ($linhas -join ' ') }
        $refs = [ordered]@{}
        foreach ($linha in $linhas) {
            if ($linha -cmatch '^([a-f0-9]{40})\s+refs/tags/([A-Za-z0-9][A-Za-z0-9._-]{0,99})(\^\{\})?$') {
                $refs[$Matches[2] + $Matches[3]] = $Matches[1]
            }
        }
        foreach ($tag in $refs.Keys) {
            if ($tag.EndsWith('.') -or $tag.EndsWith('^{}')) { continue }
            $pre = $tag -match '(?i)(?:^|[-.])(?:rc|pre|beta|alpha|test|preview)(?:\d|[-.]|$)'
            [pscustomobject]@{ Tag=$tag; commit=($refs["$tag^{}"] ?? $refs[$tag]); previa=$pre }
        }
    } finally { [Environment]::SetEnvironmentVariable('GIT_TERMINAL_PROMPT', $envAnterior, 'Process') }
}

function Atualizar-Capacidades {
    $python = Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (!$python) { return 'Python indisponível para conferir as capacidades das novas versões.' }
    $saida = & $python.Source (Join-Path $PSScriptRoot 'gerar-capacidades.py') 2>&1
    if ($LASTEXITCODE) { return "Falha ao conferir as capacidades das versões: $($saida | Select-Object -Last 1)" }
}

function Salvar-EstadoConsulta($Estado) {
    $path = Join-Path $PSScriptRoot 'atualizacoes\consulta.json'
    Confirmar-Caminho $path
    $tmp = "$path.$([guid]::NewGuid().ToString('N')).tmp"
    try {
        [IO.File]::WriteAllText($tmp, (ConvertTo-Json -InputObject $Estado -Depth 12 -Compress))
        [IO.File]::Move($tmp, $path, $true)
    } finally { [IO.File]::Delete($tmp) }
}

function Obter-NotasFork([string]$Repo, [string]$Tag, $Estado, [DateTimeOffset]$Agora) {
    $chave = "$Repo/$Tag"
    if ($Estado.notas.Contains($chave)) { return [string]$Estado.notas[$chave] }
    if ((Converter-HorarioConsulta $Estado.limiteNotas) -gt $Agora) { return '' }
    try {
        $tagUrl = [uri]::EscapeDataString($Tag)
        $res = Invoke-WebRequest "https://api.github.com/repos/$Repo/releases/tags/$tagUrl" -UserAgent 'release-inventory' -TimeoutSec 10 -SkipHttpErrorCheck
        if ($res.StatusCode -eq 200) {
            $Estado.notas[$chave] = [string](ConvertFrom-Json $res.Content).body
            return $Estado.notas[$chave]
        }
        if ($res.StatusCode -eq 404) { $Estado.notas[$chave] = '' }
        if ($res.StatusCode -in 403,429) {
            $Estado.limiteNotas = (Resolver-LimiteNotas $res.Headers $Agora).ToString('o')
            $Estado.tecnico += "Notas de $($Repo): HTTP $($res.StatusCode). Liberação informada em $($Estado.limiteNotas)."
        } elseif ($res.StatusCode -ne 404) {
            $Estado.tecnico += "Notas de $($Repo): HTTP $($res.StatusCode)."
        }
    } catch { $Estado.tecnico += "Notas de $($Repo): $($_.Exception.Message)" }
    return ''
}

function Resultado-Consulta($Estado, $Catalogo) {
    $itens = @(foreach ($item in $Estado.atualizacoes) {
        if (!$item) { continue }
        $local = $Catalogo | Where-Object id -CEQ $item.id
        if ($local.forks -and !$local.forks.sucessor -and $local.commit -ceq $item.commitAtual) { $item }
    })
    [ordered]@{
        updates=$itens; tags=($Estado.tags ?? @{}); next=[string]$Estado.proxima; limitedUntil=[string]$Estado.limiteNotas
        offline=[bool]$Estado.offline; technical=@($Estado.tecnico | Where-Object { $_ })
    }
}

function Selecionar-TagMaisNova($Tags, [version]$Instalada) {
    $calendario = $Instalada.Major -ge 2000 -and $Instalada.Major -le 2099
    $Tags | Where-Object {
        $versao = Converter-VersaoTag $_.Tag
        $mesmaFamilia = (($versao.Major -ge 2000 -and $versao.Major -le 2099) -eq $calendario)
        $versao -and !$_.previa -and $mesmaFamilia -and $versao -gt $Instalada
    } | Sort-Object { Converter-VersaoTag $_.Tag } -Descending | Select-Object -First 1
}

function Consultar-Forks($Catalogo) {
    $dir = Join-Path $PSScriptRoot 'atualizacoes'
    $lock = Join-Path $dir 'consulta.lock'
    Confirmar-Caminho $lock
    $null = [IO.Directory]::CreateDirectory($dir)
    try { $arquivo = [IO.File]::Open($lock, 'OpenOrCreate', 'ReadWrite', 'None') }
    catch [IO.IOException] { return (Resultado-Consulta (Ler-EstadoConsulta) $Catalogo) }
    try {
        $estado = Ler-EstadoConsulta
        $agora = [DateTimeOffset]::UtcNow
        if ($estado.tags -and (Converter-HorarioConsulta $estado.proxima) -gt $agora) { return (Resultado-Consulta $estado $Catalogo) }
        $estado.consultadoEm = $agora.ToString('o')
        $estado.proxima = $agora.AddHours(6).ToString('o')
        $estado.tecnico = @()
        $estado.offline = $false
        if (!$estado.notas) { $estado.notas = @{} }
        Salvar-EstadoConsulta $estado
        $previas = (Resultado-Consulta $estado $Catalogo).updates
        if (!$estado.tags) { $estado.tags = @{} }
        $repos = @($Catalogo | Where-Object forks | ForEach-Object { $_.forks.repo }) + $repoLarpCity
        foreach ($repo in $repos | Select-Object -Unique) {
            try {
                $estado.tags[$repo] = @(Listar-TagsFork $repo | Sort-Object -Property @{Expression={ Converter-VersaoTag $_.Tag };Descending=$true}, @{Expression='previa'}, @{Expression='Tag';Descending=$true})
            } catch {
                $estado.offline = $true
                $estado.tecnico += "$($repo): $($_.Exception.Message)"
            }
        }
        $estado.atualizacoes = @(foreach ($item in $Catalogo | Where-Object { $_.forks -and !$_.forks.sucessor -and $_.forks.repo -ine $repoLarpCity }) {
            $repo = $item.forks.repo
            try {
                $instalada = [version]($item.forks.tag -replace '^v', '')
                $nova = Selecionar-TagMaisNova @($estado.tags[$repo]) $instalada
                if ($nova -and !($Catalogo | Where-Object { $_.forks.repo -ieq $repo -and $_.forks.tag -ceq $nova.Tag })) {
                    $analise = Comparar-Fork $item $nova.Tag (Obter-NotasFork $repo $nova.Tag $estado $agora) -CommitAlvo $nova.commit
                    $analise.id = $item.id
                    $analise.nome = $item.nome
                    $analise.atual = $item.forks.tag
                    $analise.nova = $nova.Tag
                    $analise.commitAtual = $item.commit
                    $analise
                }
            } catch {
                $estado.tecnico += "$($repo): $($_.Exception.Message)"
                $previas | Where-Object id -CEQ $item.id
            }
        })
        Ajustar-ProximaConsulta $estado
        Salvar-EstadoConsulta $estado
        $avisoCapacidades = Atualizar-Capacidades
        if ($avisoCapacidades) { $estado.tecnico += $avisoCapacidades }
        Resultado-Consulta $estado $Catalogo
    } finally { $arquivo.Dispose() }
}

function Ajustar-ProximaConsulta($Estado) {
    $limite = Converter-HorarioConsulta $Estado.limiteNotas
    if ($limite -gt (Converter-HorarioConsulta $Estado.proxima)) { $Estado.proxima = $limite.ToString('o') }
}
