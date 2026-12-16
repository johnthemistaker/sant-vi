$caminhoCatalogo = Join-Path $PSScriptRoot 'versoes.json'
$caminhoPerfis = Join-Path $PSScriptRoot 'perfis.json'
$pastaBackupsConfig = Join-Path $PSScriptRoot 'backup-configuracoes'
$esquemaLarp = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'opcoes-larp.json') -Raw | ConvertFrom-Json -AsHashtable
$definicoesIni = [Collections.Generic.Dictionary[string,object]]::new([StringComparer]::Ordinal)
foreach ($opcao in $esquemaLarp.opcoes) { $definicoesIni.Add($opcao.chave,$opcao) }

function Normalizar-ValorIni($Def, [string]$Valor) {
    if ($Valor -ieq 'default') { return 'default' }
    if ($Def.tipo -eq 'caminho') {
        if (!$Valor -or $Valor -match '[\x00\r\n;#]') { return }
        return $Valor
    }
    if ($Def.chave -eq 'resolution') {
        $apelidos = @{'4k'='3840x2160';'2160p'='3840x2160';'1440p'='2560x1440';'1080p'='1920x1080';'936p'='1664x936';'720p'='1280x720'}
        if ($apelidos.ContainsKey($Valor)) { $Valor = $apelidos[$Valor] }
    }
    $numero = 0.0
    $numerico = [double]::TryParse($Valor,[Globalization.NumberStyles]::Float,[Globalization.CultureInfo]::InvariantCulture,[ref]$numero)
    foreach ($escolha in $Def.valores) {
        if ($escolha.valor -ieq $Valor -or ($numerico -and $null -ne $escolha.numero -and [Math]::Abs($escolha.numero-$numero) -lt 0.0001)) {
            return $escolha.valor
        }
    }
}

function Ler-ConfiguracaoIni {
    Confirmar-Caminho $ini
    $bytes = [IO.File]::ReadAllBytes($ini)
    $offset = 0
    $encoding = [Text.UTF8Encoding]::new($false,$true)
    if ($bytes.Length -ge 3 -and [Convert]::ToHexString($bytes,0,3) -eq 'EFBBBF') {
        $offset = 3
        $encoding = [Text.UTF8Encoding]::new($true,$true)
    } elseif ($bytes.Length -ge 2 -and [Convert]::ToHexString($bytes,0,2) -in 'FFFE','FEFF') {
        $offset = 2
        $encoding = [Text.UnicodeEncoding]::new($bytes[0] -eq 0xFE,$true,$true)
    }
    try { $texto = $encoding.GetString($bytes,$offset,$bytes.Length-$offset) }
    catch [Text.DecoderFallbackException] {
        if ($offset) { throw 'settings.ini contém bytes inválidos para o BOM indicado.' }
        [Text.Encoding]::RegisterProvider([Text.CodePagesEncodingProvider]::Instance)
        $encoding = [Text.Encoding]::GetEncoding(1252,[Text.EncoderFallback]::ExceptionFallback,[Text.DecoderFallback]::ExceptionFallback)
        $texto = $encoding.GetString($bytes)
    }
    $campos = @{}
    $atuais = @{}
    $quebra = [regex]::Match($texto,'\r\n|\n|\r').Value
    if (!$quebra) { $quebra = [Environment]::NewLine }
    foreach ($linha in [regex]::Matches($texto,'(?m)^[ \t]*(?<chave>[a-z_0-9]+)[ \t]*=[ \t]*(?<valor>[^;#\r\n]*?)[ \t]*(?=[;#]|\r?$)')) {
        $chave = $linha.Groups['chave'].Value
        if ($esquemaLarp.aliases.Contains($chave)) { $chave = $esquemaLarp.aliases[$chave] }
        if (!$definicoesIni.ContainsKey($chave)) { continue }
        $valor = $linha.Groups['valor']
        $campos[$chave] = $valor
        $canonico = Normalizar-ValorIni $definicoesIni[$chave] $valor.Value
        if ($canonico) { $atuais[$chave] = $canonico }
    }
    [pscustomobject]@{SHA=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes))
        Texto=$texto; Encoding=$encoding; Quebra=$quebra; Campos=$campos; Atuais=$atuais}
}

function Texto-IniAtualizado($Dados, $Mudancas) {
    $texto = $Dados.Texto
    $insercoes = [ordered]@{}
    $edicoes = foreach ($chave in $Mudancas.Keys) {
        if (!$definicoesIni.ContainsKey($chave)) { throw "Opção INI desconhecida: $chave" }
        $def = $definicoesIni[$chave]
        $valor = Normalizar-ValorIni $def ([string]$Mudancas[$chave])
        if (!$valor) { throw "Valor inválido para $($def.rotulo): $($Mudancas[$chave])" }
        $campo = $Dados.Campos[$chave]
        if ($campo) {
            if ($Dados.Atuais[$chave] -ceq $valor -and $campo.Value -ceq $valor) { continue }
            [pscustomobject]@{Indice=$campo.Index; Tamanho=$campo.Length; Valor=$valor}
        } elseif ($valor -cne 'default') {
            if (!$insercoes.Contains($def.pagina)) { $insercoes[$def.pagina] = [Collections.Generic.List[string]]::new() }
            $insercoes[$def.pagina].Add("$chave = $valor")
        }
    }
    foreach ($edicao in $edicoes | Sort-Object Indice -Descending) {
        $texto = $texto.Remove($edicao.Indice,$edicao.Tamanho).Insert($edicao.Indice,$edicao.Valor)
    }
    foreach ($pagina in $insercoes.Keys) {
        $bloco = $insercoes[$pagina] -join $Dados.Quebra
        # A última ocorrência da seção é usada quando o INI tem cabeçalhos repetidos.
        $headers = [regex]::Matches($texto, ('(?m)^[ \t]*\['+[regex]::Escape($pagina)+'\][ \t]*(?:[;#][^\r\n]*)?\r?$'))
        if ($headers.Count) {
            $header = $headers[$headers.Count-1]
            $fim = $header.Index + $header.Length
            if ($fim -lt $texto.Length -and $texto[$fim] -eq [char]10) { $fim++ }
            elseif ($fim+1 -lt $texto.Length -and $texto.Substring($fim,2) -eq [string][char]13+[char]10) { $fim+=2 }
            $prefixo = if ($fim -gt 0 -and $texto[$fim-1] -ne [char]10) { $Dados.Quebra } else { '' }
            $texto = $texto.Insert($fim,$prefixo+$bloco+$Dados.Quebra)
        } else {
            $prefixo = if (!$texto) { '' } elseif ($texto.EndsWith($Dados.Quebra)) { $Dados.Quebra } else { $Dados.Quebra+$Dados.Quebra }
            $texto += $prefixo+"[$pagina]"+$Dados.Quebra+$bloco+$Dados.Quebra
        }
    }
    $texto
}

function Ler-VariaveisDaVersao([string]$Texto) {
    $dados = [ordered]@{}
    foreach ($linha in ($Texto -split '\r?\n')) {
        if (!$linha.Trim()) { continue }
        if ($linha -cnotmatch '^ *(LARP_[A-Z0-9_]+) *=([^\x00\r\n]+)$') { throw "Use LARP_NOME=valor em cada linha. Linha inválida: $linha" }
        $nome = $Matches[1]
        $valor = $Matches[2]
        if ($dados.Contains($nome)) { throw "Variável repetida: $nome" }
        $dados[$nome] = $valor
    }
    $dados
}

function Config-DaVersao($Item) {
    [ordered]@{
        console=$Item.console
        streamBudget=$Item.streamBudget
        budgetDoOptions=if ($Item.Contains('budgetDoOptions')) { [bool]$Item.budgetDoOptions } else { $Item.lerOptionsIni -eq $true }
        taxaDoOptions=if ($Item.Contains('taxaDoOptions')) { [bool]$Item.taxaDoOptions } else { $Item.lerOptionsIni -eq $true }
        LARP_CACHE_DIR=$Item.LARP_CACHE_DIR
        ambiente=$Item.ambiente
    }
}

function Aplicar-ConfigDaVersao($Item, $Config) {
    if ($Config -isnot [Collections.IDictionary] -or $Config.ambiente -isnot [Collections.IDictionary] -or
        $Config.budgetDoOptions -isnot [bool] -or $Config.taxaDoOptions -isnot [bool] -or
        [string]$Config.streamBudget -cnotmatch '^(?:default|[1-9][0-9]{0,6})$') {
        throw 'O perfil ou a versão contém opções de ambiente inválidas.'
    }
    $nova = ConvertTo-Json -InputObject $Item -Depth 12 -Compress | ConvertFrom-Json -AsHashtable -DateKind String
    foreach ($campo in 'console','streamBudget','budgetDoOptions','taxaDoOptions','ambiente') {
        $nova[$campo] = $Config[$campo]
    }
    if ($Config.Contains('LARP_CACHE_DIR')) {
        if ($Config.LARP_CACHE_DIR) { $nova['LARP_CACHE_DIR'] = $Config.LARP_CACHE_DIR }
        elseif ($nova.Contains('LARP_CACHE_DIR')) { $null = $nova.Remove('LARP_CACHE_DIR') }
    }
    $planoAnterior = Resolver-Versao $Item
    $planoNovo = Resolver-Versao $nova
    $mudou = $planoAnterior.Chave -cne $planoNovo.Chave
    if ($mudou -and $nova.manifestoIdentidade) { $null = $nova.Remove('manifestoIdentidade') }
    [pscustomobject]@{Item=$nova; IdentidadeMudou=$mudou}
}

function Gravar-TextoConfiguracao([string]$Caminho,[string]$Texto,[Text.Encoding]$Encoding) {
    Confirmar-Caminho $Caminho
    $tmp = "$Caminho.$([Guid]::NewGuid().ToString('N')).tmp"
    try {
        [IO.File]::WriteAllText($tmp,$Texto,$Encoding)
        if ([IO.File]::Exists($Caminho)) { [IO.File]::Replace($tmp,$Caminho,[NullString]::Value) }
        else { [IO.File]::Move($tmp,$Caminho) }
    } finally { [IO.File]::Delete($tmp) }
}

function Gravar-ComBackups($Arquivos) {
    Confirmar-Caminho $pastaBackupsConfig
    $id = '{0}-{1}' -f (Get-Date -Format yyyyMMdd-HHmmss-fff),[Guid]::NewGuid().ToString('N').Substring(0,8)
    $pasta = Join-Path $pastaBackupsConfig $id
    $null = [IO.Directory]::CreateDirectory($pasta)
    foreach ($arquivo in $Arquivos) {
        Confirmar-Caminho $arquivo.Caminho
        if ($arquivo.SHA) {
            $arquivo.Backup = Join-Path $pasta (Split-Path -Leaf $arquivo.Caminho)
            [IO.File]::Copy($arquivo.Caminho,$arquivo.Backup)
            if ((Hash-Arquivo $arquivo.Backup) -cne $arquivo.SHA) { throw "O arquivo mudou durante o backup: $($arquivo.Caminho)" }
        }
    }
    $gravados = [Collections.Generic.List[object]]::new()
    try {
        foreach ($arquivo in $Arquivos) {
            $atual = if (Test-Path -LiteralPath $arquivo.Caminho -PathType Leaf) { Hash-Arquivo $arquivo.Caminho }
            if ([string]$atual -cne [string]$arquivo.SHA) { throw "O arquivo mudou. Recarregue a configuração: $($arquivo.Caminho)" }
            if ($arquivo.Alterado) {
                Gravar-TextoConfiguracao $arquivo.Caminho $arquivo.Texto $arquivo.Encoding
                $gravados.Add($arquivo)
            }
        }
    } catch {
        $motivo = $_
        for ($i=$gravados.Count-1; $i -ge 0; $i--) {
            $arquivo = $gravados[$i]
            try {
                if ($arquivo.Backup) {
                    Copiar-Atomico $arquivo.Backup $arquivo.Caminho
                    if ((Hash-Arquivo $arquivo.Caminho) -cne $arquivo.SHA) { throw 'SHA do retorno divergente.' }
                } else { [IO.File]::Delete($arquivo.Caminho) }
            } catch { throw "Falha na gravação e no retorno de $($arquivo.Caminho). Cópias em $pasta. $motivo / $_" }
        }
        throw $motivo
    }
    $pasta
}

function Salvar-Configuracao($MudancasIni, [string]$ShaIni, [string]$IdVersao, $ConfigVersao, [string]$ShaCatalogo) {
    $dono = "owner=lancador-configuracao pid=$PID desde $(Get-Date -Format o)"
    Entrar-Trava $dono $false
    try {
        Confirmar-PCDisponivel
        $arquivos = [Collections.Generic.List[object]]::new()
        $termo = $false
        if ($null -ne $MudancasIni) {
            $dados = Ler-ConfiguracaoIni
            if ($dados.SHA -cne $ShaIni) { throw 'settings.ini mudou desde a leitura. Recarregue o editor.' }
            $texto = Texto-IniAtualizado $dados $MudancasIni
            $arquivos.Add(@{Caminho=$ini; SHA=$dados.SHA; Texto=$texto; Encoding=$dados.Encoding; Alterado=$texto -cne $dados.Texto})
        }
        if ($null -ne $ConfigVersao) {
            if ((Hash-Arquivo $caminhoCatalogo) -cne $ShaCatalogo) { throw 'versoes.json mudou desde a leitura. Atualize o catálogo.' }
            $lista = @(Ler-Catalogo)
            $indice = -1
            for ($i=0; $i -lt $lista.Count; $i++) { if ($lista[$i].id -ceq $IdVersao) { $indice=$i; break } }
            if ($indice -lt 0) { throw "Versão ausente do catálogo: $IdVersao" }
            $nova = Aplicar-ConfigDaVersao $lista[$indice] $ConfigVersao
            $termo = $nova.IdentidadeMudou
            $lista[$indice] = $nova.Item
            $texto = (ConvertTo-Json -InputObject $lista -Depth 14)+[Environment]::NewLine
            $arquivos.Add(@{Caminho=$caminhoCatalogo; SHA=$ShaCatalogo; Texto=$texto
                Encoding=[Text.UTF8Encoding]::new($false); Alterado=$texto -cne [IO.File]::ReadAllText($caminhoCatalogo)})
        }
        if (!$arquivos.Count) { throw 'Nenhuma configuração foi informada.' }
        $backup = Gravar-ComBackups $arquivos
        [pscustomobject]@{Backup=$backup; IdentidadeMudou=$termo}
    } finally { Remover-MarcadorProprio $trava $dono }
}

function Ler-Perfis {
    Confirmar-Caminho $caminhoPerfis
    if (Test-Path -LiteralPath $caminhoPerfis -PathType Leaf) {
        Get-Content -LiteralPath $caminhoPerfis -Raw | ConvertFrom-Json -AsHashtable -DateKind String
    }
}

function Guardar-Perfil([string]$Nome,$Item,$MudancasIni) {
    $Nome = $Nome.Trim()
    if (!$Nome -or $Nome.Length -gt 80 -or $Nome -match '[\x00-\x1f]') { throw 'Informe um nome de perfil de até 80 caracteres.' }
    $dono = "owner=lancador-perfis pid=$PID desde $(Get-Date -Format o)"
    Entrar-Trava $dono $false
    try {
        $sha = if (Test-Path -LiteralPath $caminhoPerfis -PathType Leaf) { Hash-Arquivo $caminhoPerfis }
        $lista = @(Ler-Perfis | Where-Object nome -INE $Nome)
        $dados = Ler-ConfiguracaoIni
        $valores = [ordered]@{}
        foreach ($def in $esquemaLarp.opcoes) {
            $chave = $def.chave
            $valores[$chave] = if ($MudancasIni -and $MudancasIni.ContainsKey($chave)) { $MudancasIni[$chave] }
                elseif ($dados.Atuais.ContainsKey($chave)) { $dados.Atuais[$chave] } else { 'default' }
        }
        $config = Config-DaVersao $Item
        $plano = Resolver-Versao $Item
        # Um perfil reaplica os valores selecionados neste momento, mesmo se options.ini mudar.
        $config.ambiente = [ordered]@{}
        foreach ($chave in $Item.ambiente.Keys) { $config.ambiente[$chave] = $Item.ambiente[$chave] }
        if ($config.taxaDoOptions) { $config.ambiente['LARP_FRAME_RATE'] = $plano.Ambiente['LARP_FRAME_RATE'] }
        $config.taxaDoOptions = $config.budgetDoOptions = $false
        $config.streamBudget = $plano.Budget
        $lista += [ordered]@{nome=$Nome; versao=$Item.id; ini=$valores; runtime=$config}
        $arquivo = @{Caminho=$caminhoPerfis; SHA=$sha; Texto=(ConvertTo-Json -InputObject $lista -Depth 14)
            Encoding=[Text.UTF8Encoding]::new($false); Alterado=$true}
        $null = Gravar-ComBackups @($arquivo)
        $Nome
    } finally { Remover-MarcadorProprio $trava $dono }
}
