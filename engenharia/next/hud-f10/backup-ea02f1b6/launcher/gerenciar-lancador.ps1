#Requires -Version 7.5
[CmdletBinding()]
param(
    [ValidateSet('Inventario','Consultar','Detalhar','PrepararXeFG','Instalar','Atualizar','Limpar','Retirar')][string]$Acao = 'Inventario',
    [ValidatePattern('^[a-z0-9-]*$')][string]$Versao = '',
    [ValidatePattern('^[a-z0-9-]*$')][string]$Ativa = '',
    [ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9._-]*$')][string]$Tag,
    [ValidateSet('cache','logs','build')][string]$Categoria,
    [long]$BytesConfirmados = -1,
    [ValidatePattern('^[A-F0-9]{64}$')][string]$RetiradaConfirmada,
    [ValidatePattern("^[a-f0-9]{40}$")][string]$CommitEsperado,
    [ValidateSet('compatível','frio','reaquecer','isolado')][string]$CacheConfirmado,
    [switch]$SemMigrar
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$PSStyle.OutputRendering = 'PlainText'
. (Join-Path $PSScriptRoot 'procedimento.ps1')
. (Join-Path $PSScriptRoot 'fork-compatibilidade.ps1')
. (Join-Path $PSScriptRoot 'consulta-forks.ps1')
. (Join-Path $PSScriptRoot 'detalhes-forks.ps1')
. (Join-Path $PSScriptRoot 'instalar-larpcity.ps1')
. (Join-Path $PSScriptRoot 'intel-xefg.ps1')
$atividade = Join-Path $PSScriptRoot 'atividade'
$catalogo = Join-Path $PSScriptRoot 'versoes.json'
$catalogoAtual = @(Ler-Catalogo)
$pastaForks = Join-Path (Split-Path $PSScriptRoot) 'Sant-VI\forks'
$medicoes = Join-Path $raiz 'medicoes'

function Somar-Arquivos($Arquivos) {
    return [long](($Arquivos | Measure-Object Length -Sum).Sum ?? 0)
}

function Medir-Pasta([string]$Caminho, [hashtable]$Memo) {
    if ($Memo.Contains($Caminho)) { return $Memo[$Caminho] }
    if (!(Test-Path -LiteralPath $Caminho -PathType Container)) { return 0L }
    $Pilha = [Collections.Generic.Stack[string]]::new()
    $Pilha.Push($Caminho)
    $total = 0L
    while ($Pilha.Count) {
        foreach ($arquivo in Get-ChildItem -LiteralPath $Pilha.Pop() -Force) {
            if ($arquivo.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
            if ($arquivo.PSIsContainer) { $Pilha.Push($arquivo.FullName) } else { $total += $arquivo.Length }
        }
    }
    $Memo[$Caminho] = $total
    return $total
}

function Obter-Pastas($Item) {
    $cache = if ($Item.LARP_CACHE_DIR) { $Item.LARP_CACHE_DIR } else { $cacheComum }
    $dados = $Item.ambiente['LARP_DATA_DIR']
    if (!$dados) { $dados = $save }
    $privado = if ($Item.forks) {
        $inst = [IO.Path]::GetFullPath($Item.forks.instancia)
        [IO.Path]::GetDirectoryName($inst) -ieq $pastaForks -and $cache -ieq (Join-Path $inst 'cache')
    } else {
        $cache -ieq (Join-Path $PSScriptRoot "fg\$($Item.id)\cache")
    }
    [pscustomobject]@{ Cache=$cache; Dados=$dados; Privado=$privado }
}

function Obter-Referencias($Valor) {
    if ($Valor -is [Collections.IDictionary]) {
        foreach ($v in $Valor.Values) { Obter-Referencias $v }
    } elseif ($Valor -is [Collections.IList]) {
        foreach ($v in $Valor) { Obter-Referencias $v }
    } elseif ($Valor -is [string] -and [IO.Path]::IsPathFullyQualified($Valor)) {
        [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath($Valor))
    }
}

function Resolver-Referencia([string]$Caminho) {
    # Também verifica aliases por junção no caminho de outra versão.
    $entrada = Get-Item -LiteralPath $Caminho -Force -ErrorAction SilentlyContinue
    if ($entrada -and ($entrada.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        $destino = $entrada.ResolveLinkTarget($true)
        if (!$destino) { throw "Não foi possível conferir o destino do link: $Caminho" }
        return $destino.FullName
    }
    $pai = [IO.Path]::GetDirectoryName($Caminho)
    if (!$pai) { return $Caminho }
    Join-Path (Resolver-Referencia $pai) ([IO.Path]::GetFileName($Caminho))
}

function Testar-Sobreposicao([string]$A, [string]$B) {
    $A -ieq $B -or $A.StartsWith($B.TrimEnd('\') + '\', 'OrdinalIgnoreCase') -or
        $B.StartsWith($A.TrimEnd('\') + '\', 'OrdinalIgnoreCase')
}

function Obter-PlanoRetirada($Item, $Catalogo) {
    if ($Item.estado -eq 'em-uso') { throw 'A versão em uso no catálogo está protegida.' }
    if (!$Item.forks) { throw 'Somente instalações isoladas com substituta no catálogo podem ser removidas aqui.' }
    $candidatas = @($Catalogo | Where-Object {
        $_.id -cne $Item.id -and $_.forks.repo -ieq $Item.forks.repo -and
            ($_.id -ceq $Item.forks.sucessor -or $_.forks.predecessor -ceq $Item.id)
    })
    if (!$candidatas.Count) { throw 'Nenhuma substituta instalada está vinculada a esta versão.' }
    $inst = [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath($Item.forks.instancia))
    $bin = Join-Path $inst 'bin'
    if ([IO.Path]::GetDirectoryName($inst) -ine $pastaForks -or
        [IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($Item.exe)) -ine $bin) {
        throw 'Pasta de executáveis fora da área permitida para instalações isoladas.'
    }
    Confirmar-Caminho $bin
    Confirmar-Arvore $bin
    if (!(Test-Path -LiteralPath $Item.exe -PathType Leaf) -or (Hash-Arquivo $Item.exe) -ine $Item.sha256) {
        throw 'O executável desta versão está ausente ou diverge do SHA-256 do catálogo.'
    }
    $nova = $null
    foreach ($candidata in $candidatas) {
        if (!(Test-Path -LiteralPath $candidata.exe -PathType Leaf)) { continue }
        Confirmar-Caminho $candidata.exe
        if ((Hash-Arquivo $candidata.exe) -ieq $candidata.sha256) {
            $nova = $candidata
            break
        }
    }
    if (!$nova) { throw 'O executável da substituta está ausente ou diverge do SHA-256 do catálogo.' }

    foreach ($outra in $Catalogo | Where-Object id -CNE $Item.id) {
        foreach ($referencia in Obter-Referencias $outra) {
            if ((Testar-Sobreposicao $bin $referencia) -or
                (Testar-Sobreposicao $bin (Resolver-Referencia $referencia))) {
                throw "A pasta de executáveis é usada também por $($outra.nome)."
            }
        }
    }
    $pastas = Obter-Pastas $Item
    foreach ($referencia in Obter-Referencias @($pastas.Cache,$pastas.Dados,$Item.manifestoStore,$Item.configCandidata,$Item.configOficial,$save,$cacheComum,$mestre)) {
        if ((Testar-Sobreposicao $bin $referencia) -or
            (Testar-Sobreposicao $bin (Resolver-Referencia $referencia))) {
            throw 'Dados, cache, manifesto ou configuração usam a pasta de executáveis.'
        }
    }

    $controles = Join-Path $bin 'bindings.ini'
    $bytes = 0L
    foreach ($arquivo in Get-ChildItem -LiteralPath $bin -Recurse -Force) {
        if ($arquivo.FullName -ieq $controles -and !$arquivo.PSIsContainer) { continue }
        if ($arquivo.Name -match '^(data|saves?|storage|cache|profiles?|logs?|manifestos?)$|\.(ini|sav|srm|log)$') {
            throw "A pasta de executáveis contém dados ou configurações que precisam ser preservados: $($arquivo.Name)."
        }
        if (!$arquivo.PSIsContainer) { $bytes += $arquivo.Length }
    }
    $token = Hash-Texto ((@($Item.id,$Item.commit,$Item.sha256,$bin,$nova.id,$nova.commit,$nova.sha256,$bytes) | ConvertTo-Json -Compress))
    @{ bytes=$bytes; token=$token; pasta=$bin; substituta=$nova.nome }
}

function Obter-Build($Item) {
    if (!$Item.forks) { return }
    $proveniencia = Join-Path $Item.forks.instancia 'proveniencia.json'
    if (!(Test-Path -LiteralPath $proveniencia -PathType Leaf)) { return }
    Confirmar-Caminho $proveniencia
    $registro = Get-Content -LiteralPath $proveniencia -Raw | ConvertFrom-Json
    if (!$registro.pastaBuild -or $registro.sha256 -cne $Item.sha256) { return }
    $alvo = [IO.Path]::GetFullPath($registro.pastaBuild)
    $fonte = [IO.Path]::GetDirectoryName($alvo)
    if ([IO.Path]::GetFileName($alvo) -ine 'target' -or [IO.Path]::GetFileName($fonte) -notlike "fonte-*-$($Item.forks.tag)" -or
        [IO.Path]::GetDirectoryName($fonte) -ine 'C:\ReC-relatorios\_work\forks') { return }
    $baseReal = Join-Path $baseRelatorios '_work\forks'
    Join-Path (Join-Path $baseReal ([IO.Path]::GetFileName($fonte))) 'target'
}

function Obter-Logs($Item, $Arquivos) {
    $sufixo = [regex]::Escape($Item.id)
    @($Arquivos | Where-Object Name -CMatch "^nativo-[0-9-]+-$sufixo-(partida|preload|backup|seco)\.(log|err)$")
}

function Medir-Partidas($Logs) {
    $intervalos = foreach ($arquivo in $Logs) {
        $reader = [IO.File]::OpenText($arquivo.FullName)
        try {
            $primeiro = $null
            $ultimo = $null
            while ($null -ne ($linha = $reader.ReadLine())) {
                $limpa = $linha -replace '\x1b\[[0-?]*[ -/]*[@-~]', ''
                if ($limpa -cmatch '^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z)\s') {
                    $valor = [DateTimeOffset]::Parse($Matches[1], [Globalization.CultureInfo]::InvariantCulture)
                    if (!$primeiro) { $primeiro = $valor }
                    $ultimo = $valor
                }
            }
            if ($primeiro -and $ultimo -ge $primeiro) { [pscustomobject]@{Inicio=$primeiro; Fim=$ultimo} }
        } finally { $reader.Dispose() }
    }
    $total = 0
    $fim = $null
    foreach ($intervalo in $intervalos | Sort-Object Inicio) {
        if ($fim -and $fim -ge $intervalo.Fim) { continue }
        $inicio = if ($fim -and $fim -gt $intervalo.Inicio) { $fim } else { $intervalo.Inicio }
        $total += ($intervalo.Fim - $inicio).TotalSeconds
        $fim = $intervalo.Fim
    }
    [pscustomobject]@{ Segundos=[long]$total; Ultima=$(if ($fim) { $fim.ToString('o') } else { $null }) }
}

try {
    if ($Acao -eq 'Inventario') {
        $arquivos = @(Get-ChildItem -LiteralPath $atividade -File -ErrorAction SilentlyContinue)
        $pastasSessoes = @(Get-ChildItem -LiteralPath $medicoes,$sessoes -Directory -ErrorAction SilentlyContinue)
        $memo = @{}
        $linhas = @(foreach ($item in $catalogoAtual) {
            $pastas = Obter-Pastas $item
            $logs = @(Obter-Logs $item $arquivos)
            $sufixo = [regex]::Escape($item.id)
            $arquivosPartidas = @($logs | Where-Object Name -CLike '*-partida.err')
            $logsPastas = 0L
            foreach ($sessao in $pastasSessoes | Where-Object Name -CMatch "^$sufixo-\d") {
                if ($sessao.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
                $nomeLog = Join-Path $sessao.FullName 'play.log.err'
                $logsPastas += Medir-Pasta $sessao.FullName $memo
                if ((Test-Path -LiteralPath $nomeLog -PathType Leaf) -and !($sessao.Name -match 'preload') -and
                    !(Test-Path -LiteralPath (Join-Path $sessao.FullName 'preload-verificacao.json'))) {
                    $meta = Join-Path $sessao.FullName 'sessao-resultado.json'
                    if ((Test-Path -LiteralPath $meta) -and ((Get-Content -LiteralPath $meta -Raw | ConvertFrom-Json).modo -in 'preload','seco','backup')) { continue }
                    $arquivosPartidas += Get-Item -LiteralPath $nomeLog
                }
            }
            $uso = Medir-Partidas $arquivosPartidas
            $exe = Get-Item -LiteralPath $item.exe -ErrorAction SilentlyContinue
            $dependencias = if ($item.forks) { [Math]::Max(0L, (Medir-Pasta (Split-Path $item.exe) $memo) - $exe.Length) } else { 0L }
            $cacheBytes = Medir-Pasta $pastas.Cache $memo
            $plano = $null
            $bloqueio = $null
            try { $plano = Obter-PlanoRetirada $item $catalogoAtual }
            catch { $bloqueio = $_.Exception.Message }
            [ordered]@{
                id=$item.id; nome=$item.nome; exe=[long]($exe.Length ?? 0); dependencias=$dependencias; cache=$cacheBytes
                dados=(Medir-Pasta $pastas.Dados $memo); logs=((Somar-Arquivos $logs) + $logsPastas)
                logsRemoviveis=(Somar-Arquivos @($logs | Where-Object Name -CMatch '-(seco|backup)\.(log|err)$'))
                cacheRemovivel=[bool]$pastas.Privado; segundos=$uso.Segundos; ultima=$uso.Ultima
                build=$(if ($pastaBuild = Obter-Build $item) { Medir-Pasta $pastaBuild $memo } else { 0L })
                retirada=$plano; retiradaBloqueio=$bloqueio
            }
        })
        ConvertTo-Json -InputObject $linhas -Depth 6 -Compress
        exit 0
    }
    if ($Acao -eq 'Consultar') {
        Consultar-Forks $catalogoAtual | ConvertTo-Json -Depth 12 -Compress
        exit 0
    }
    if ($Acao -eq 'Detalhar') {
        if (!$Tag) { throw 'Selecione uma versão.' }
        Detalhar-Fork $catalogoAtual $Versao $Tag | ConvertTo-Json -Depth 12 -Compress
        exit 0
    }
    $item = $catalogoAtual | Where-Object id -CEQ $Versao
    if ($Acao -eq 'PrepararXeFG') {
        Preparar-IntelXeFG $item
        @{ id=$null; mensagem='SDK Intel XeFG conferido e disponível para as builds Clancy compatíveis.' } | ConvertTo-Json -Compress
        exit 0
    }
    if ($Acao -in 'Atualizar','Instalar') {
        $oficial = $Acao -eq 'Instalar' -and $Versao -ceq 'larpcity-oficial'
        if ((!$oficial -and !$item.forks) -or !$Tag -or !$CommitEsperado) { throw 'Consulte e confirme uma release.' }
        if (Test-Path -LiteralPath $pausa) { throw 'Fila pausada.' }
        Confirmar-PCDisponivel
        $dir = Join-Path $PSScriptRoot 'atualizacoes'
        Confirmar-Caminho $dir
        $null = [IO.Directory]::CreateDirectory($dir)
        $arquivo = Join-Path $dir ("{0}-{1}-{2}-{3}.log" -f $Versao,$Tag,(Get-Date -Format yyyyMMdd-HHmmss),$PID)
        if ($oficial) {
            try { $novo = Instalar-LarpCity $Tag $CommitEsperado 6>> $arquivo }
            catch {
                Add-Content -LiteralPath $arquivo -Value $_.Exception.Message
                throw "$($_.Exception.Message) Log: $arquivo"
            }
        } else {
            $parametros = @('-Repo',$item.forks.repo,'-Tag',$Tag,'-AtualizarDe',$Versao,'-CommitEsperado',$CommitEsperado)
            if ($CacheConfirmado) { $parametros += '-CacheConfirmado',$CacheConfirmado }
            if ($Acao -eq 'Instalar') {
                $estado = Ler-EstadoConsulta
                $detalhe = $estado.detalhes["$Versao/$Tag/$CommitEsperado"]
                if (!$detalhe -or $detalhe.bloqueada -or $detalhe.instaladaId -or
                    [bool]$detalhe.limpa -ne [bool]$SemMigrar) { throw 'Leia os detalhes da versão e confirme novamente.' }
                $parametros += '-EscolhaManual'
                if ($SemMigrar) { $parametros += '-SemMigrar' }
            }
            & pwsh -NoProfile -File (Join-Path $PSScriptRoot 'adicionar-fork.ps1') @parametros *>&1 | Out-File -LiteralPath $arquivo -Encoding utf8
            if ($LASTEXITCODE -ne 0) { throw "A instalação falhou. Confira $arquivo." }
            $novo = (Ler-Catalogo | Where-Object { $_.forks.repo -ieq $item.forks.repo -and $_.forks.tag -ceq $Tag }).id
        }
        $entradaNova = Ler-Catalogo | Where-Object id -CEQ $novo
        if (!$entradaNova) { throw 'A versão instalada não apareceu no catálogo.' }
        $reciboNovo = Join-Path $entradaNova.LARP_CACHE_DIR 'preload-concluido.sha256'
        $cacheMsg = if (Test-Path -LiteralPath $reciboNovo -PathType Leaf) { 'Cache de shaders reaproveitado.' }
            elseif ($entradaNova.forks.preload) { 'Aquecimento disponível para a nova tag.' } else { 'O runtime prepara o cache durante a partida.' }
        $avisoCapacidades = Atualizar-Capacidades
        if ($avisoCapacidades) { $cacheMsg += " $avisoCapacidades" }
        @{ id=$novo; mensagem="Versão instalada. $cacheMsg Log: $arquivo" } | ConvertTo-Json -Compress
        exit 0
    }
    if (!$item) { throw 'Versão não encontrada.' }

    $dono = "owner=armazenamento-$Versao pid=$PID"
    if ($Acao -ne 'Retirar' -and (Test-Path -LiteralPath $pausa)) { throw 'Fila pausada.' }
    Entrar-Trava $dono $false
    try {
        if ($Acao -ne 'Retirar' -and (Test-Path -LiteralPath $pausa)) { throw 'Fila pausada.' }
        $catalogoTravado = @(Ler-Catalogo)
        $pesados += @($catalogoTravado | ForEach-Object { [IO.Path]::GetFileNameWithoutExtension($_.exe) })
        Confirmar-PCDisponivel
        $item = $catalogoTravado | Where-Object id -CEQ $Versao
        if (!$item -or !$Ativa -or $item.id -ceq $Ativa -or $item.estado -ceq 'em-uso') {
            throw 'A versão em uso está protegida.'
        }
        if ($Acao -eq 'Retirar') {
            if (Test-Path -LiteralPath $travaArquivo) { throw 'Há um arquivamento em andamento.' }
            if (!($catalogoTravado | Where-Object id -CEQ $Ativa)) { throw 'A versão selecionada mudou. Reabra o Sant Launcher.' }
            $plano = Obter-PlanoRetirada $item $catalogoTravado
            if ($plano.token -cne $RetiradaConfirmada -or $plano.bytes -ne $BytesConfirmados) {
                throw 'Os arquivos ou o catálogo mudaram. Atualize a verificação e confirme novamente.'
            }
            $bin = $plano.pasta
            $inst = [IO.Path]::GetDirectoryName($bin)
            $sufixo = [guid]::NewGuid().ToString('N')
            $transitorio = Join-Path $inst ".retirada-bin-$sufixo"
            $tmp = "$catalogo.$sufixo.tmp"
            $backup = "$catalogo.antes-retirar-$Versao-$sufixo.bak"
            Confirmar-Caminho $catalogo
            Confirmar-Caminho $transitorio
            $controles = Join-Path $bin 'bindings.ini'
            $controlesPreservados = Test-Path -LiteralPath $controles -PathType Leaf
            $movido = $false
            $binRecriado = $false
            try {
                [IO.Directory]::Move($bin, $transitorio)
                $movido = $true
                if ($controlesPreservados) {
                    $null = [IO.Directory]::CreateDirectory($bin)
                    $binRecriado = $true
                    [IO.File]::Copy((Join-Path $transitorio 'bindings.ini'), $controles)
                }
                [IO.File]::WriteAllText($tmp, (ConvertTo-Json -InputObject @($catalogoTravado | Where-Object id -CNE $Versao) -Depth 14))
                [IO.File]::Replace($tmp, $catalogo, $backup)
            } catch {
                if ($binRecriado) {
                    Confirmar-Caminho $controles
                    [IO.File]::Delete($controles)
                    [IO.Directory]::Delete($bin)
                }
                if ($movido) { [IO.Directory]::Move($transitorio, $bin) }
                throw
            } finally { [IO.File]::Delete($tmp) }

            $mensagem = "$($item.nome) removida. Dados, cache, configurações e logs preservados."
            try {
                if ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($transitorio)) -ine $inst) { throw 'Alvo da retirada inválido.' }
                Confirmar-Caminho $transitorio
                Confirmar-Arvore $transitorio
                Remove-Item -LiteralPath $transitorio -Recurse -Force
            } catch {
                $mensagem = "$($item.nome) saiu do catálogo, mas a limpeza ficou incompleta em $transitorio. $($_.Exception.Message)"
            }
            @{mensagem=$mensagem} | ConvertTo-Json -Compress
            exit 0
        }
        $pastas = Obter-Pastas $item
        if ($Categoria -eq 'cache') {
            if (!$pastas.Privado -or !$pastas.Cache -or $pastas.Cache -ieq $cacheComum) { throw 'Cache compartilhado protegido.' }
            $alvo = [IO.Path]::GetFullPath($pastas.Cache)
            foreach ($outra in $catalogoTravado | Where-Object id -CNE $item.id) {
                $outros = Obter-Pastas $outra
                foreach ($raizProtegida in $outros.Cache,$outros.Dados,(Split-Path $outra.exe)) {
                    $absoluta = [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath($raizProtegida))
                    if ($alvo -ieq $absoluta -or $alvo.StartsWith("$absoluta\", 'OrdinalIgnoreCase') -or
                        $absoluta.StartsWith("$alvo\", 'OrdinalIgnoreCase')) { throw 'Diretório referenciado por outra versão.' }
                }
            }
            Confirmar-Caminho $alvo
            Confirmar-Arvore $alvo
            $bytes = Medir-Pasta $alvo @{}
            if ($bytes -le 0 -or $bytes -ne $BytesConfirmados) { throw 'O tamanho do cache mudou. Recarregue o inventário.' }
            foreach ($filho in Get-ChildItem -LiteralPath $alvo -Force) { Remove-Item -LiteralPath $filho.FullName -Recurse -Force }
            [IO.File]::WriteAllText((Join-Path $alvo 'preload-limpo'), [DateTimeOffset]::UtcNow.ToString('o'))
        } elseif ($Categoria -eq 'build') {
            $alvo = Obter-Build $item
            if (!$alvo -or (Hash-Arquivo $item.exe) -cne $item.sha256) { throw 'Build separado ou executável verificado indisponível.' }
            Confirmar-Caminho $alvo
            Confirmar-Arvore $alvo
            $bytes = Medir-Pasta $alvo @{}
            if ($bytes -le 0 -or $bytes -ne $BytesConfirmados) { throw 'O tamanho mudou. Recarregue o inventário.' }
            Remove-Item -LiteralPath $alvo -Recurse -Force
        } elseif ($Categoria -eq 'logs') {
            Confirmar-Caminho $atividade
            $alvos = @(Obter-Logs $item @(Get-ChildItem -LiteralPath $atividade -File) | Where-Object Name -CMatch '-(seco|backup)\.(log|err)$')
            $bytes = Somar-Arquivos $alvos
            if ($bytes -le 0 -or $bytes -ne $BytesConfirmados) { throw 'O tamanho dos logs mudou. Recarregue o inventário.' }
            foreach ($arquivo in $alvos) { Confirmar-Caminho $arquivo.FullName }
            foreach ($arquivo in $alvos) { Remove-Item -LiteralPath $arquivo.FullName }
        } else { throw 'Selecione cache, build ou logs técnicos.' }
        @{mensagem="Limpeza concluída. $bytes bytes em arquivos removidos."} | ConvertTo-Json -Compress
    } finally { Remover-MarcadorProprio $trava $dono }
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
