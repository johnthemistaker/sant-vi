[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Versao,
    [ValidateSet('partida','preload','seco','backup')][string]$Modo = 'seco',
    [ValidateSet('','series-s','series-x')][string]$Console = '',
    [ValidateSet('anr','uniforme')][string]$FgNativo,
    [ValidateRange(2,4)][int]$IntelXeFG,
    [switch]$IntelXeSS,
    [switch]$Seco,
    [switch]$UmaPassagem
)
$ErrorActionPreference = 'Stop'
if ([Console]::IsOutputRedirected) {
    [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
}
try {
    . (Join-Path $PSScriptRoot 'procedimento.ps1')
    . (Join-Path $PSScriptRoot 'anr-local.ps1')
    . (Join-Path $PSScriptRoot 'intel-xefg.ps1')
    if ($Versao -cin 'fg-anr','fg-uniforme') {
        if (!$FgNativo) { $FgNativo = $Versao.Substring(3) }
        $Versao = 'fg-nativo'
    }
    $item = Ler-Catalogo | Where-Object id -CEQ $Versao
    if (!$item) { throw "Versão desconhecida: $Versao" }
    if ($item.id -ceq 'sant-vi-next') {
        if ($FgNativo -or $UmaPassagem) {
            throw 'Sant-VI Next usa os geradores da própria build.'
        }
        $intelNext = @{}
        if ($IntelXeFG) { $intelNext.IntelXeFG = $IntelXeFG }
        if ($IntelXeSS) { $intelNext.IntelXeSS = $true }
        & (Join-Path $PSScriptRoot 'jogar-sant-vi-next.ps1') @intelNext -Config $item.configCandidata -Console $Console -Modo $Modo -Seco:$Seco
        exit $LASTEXITCODE
    }
    if ($Console) { $item.console = $Console }
    if (($IntelXeFG -or $IntelXeSS) -and ($FgNativo -or $Modo -notin 'seco','partida')) {
        throw 'Intel XeSS exige partida ou modo seco com um gerador compatível.'
    }
    if ($UmaPassagem -and $Modo -ne 'preload') { throw 'UmaPassagem exige o modo preload.' }
    if ($FgNativo -and !$item.forks -and $Versao -cnotin 'fg-nativo','ciclo1') { throw 'Build sem receita FG nativo.' }
    if ($Versao -cin 'fg-nativo','fg-streamline' -and $Modo -ne 'backup' -and !$IntelXeFG -and !$IntelXeSS) {
        if ($UmaPassagem) { throw 'UmaPassagem não é uma opção do procedimento da variante FG.' }
        $argsFg = @{ Config = $item.configCandidata; Console = $item.console }
        if ($FgNativo) { $argsFg.FgNativo = $FgNativo }
        if ($Modo -ne 'seco') { $argsFg.Modo = $Modo }
        if ($Seco -or $Modo -eq 'seco') { $argsFg.Seco = $true }
        & $item.scriptCandidata @argsFg
        exit 0
    }
    if ($item.forks) {
        $opcoesFork = @{}
        if ($IntelXeFG) { $opcoesFork.IntelXeFG = $IntelXeFG }
        if ($IntelXeSS) { $opcoesFork.IntelXeSS = $true }
        if ($FgNativo) { $opcoesFork.FgNativo = $FgNativo }
        & (Join-Path $PSScriptRoot 'jogar-fork.ps1') -Versao $Versao -Console $Console -Modo $Modo -Seco:$Seco @opcoesFork
        exit $LASTEXITCODE
    }
    if ($Modo -eq 'backup' -and !$Seco) {
        $dono = "owner=lancador-backup pid=$PID desde $(Get-Date -Format o)"
        Entrar-Trava $dono $false
        try {
            Confirmar-PCDisponivel
            Fazer-Backup
        } finally { Remover-MarcadorProprio $trava $dono }
        exit 0
    }
    $receitaAnr = $null
    if ($FgNativo -and $Versao -ceq 'ciclo1') {
        if ($FgNativo -cne 'anr' -or $item.console -ne 'series-x') { throw 'ANR no Ciclo 1 exige Series X.' }
        $receitaAnr = Resolver-AnrLocal $item
        $item.exe = $receitaAnr.Exe
        $item.sha256 = $receitaAnr.SHA
        $item.manifestoIdentidade = $null
        Escrever-Etapa exe ok 'Variante local, dependências e DLL da Apex conferidas. ANR 2× solicitado.'
    }
    $receitaXeFG = $null
    if ($IntelXeFG -or $IntelXeSS) {
        if ($Versao -cin 'fg-nativo','fg-streamline' -and $item.console -cne 'series-x') {
            throw 'Esta variante exige Series X.'
        }
        $receitaXeFG = Resolver-IntelXe $item $IntelXeFG ([bool]$IntelXeSS)
        $item.exe = $receitaXeFG.Exe
        $item.sha256 = $receitaXeFG.SHA
        $item.manifestoIdentidade = $null
        Escrever-Etapa exe ok 'SDK Intel XeSS e executável conferidos.'
    }
    $plano = Resolver-Versao $item $receitaAnr $receitaXeFG
    Escrever-Etapa exe ativo 'Conferindo executável e SHA-256.'
    $atual = if (Test-Path -LiteralPath $plano.Exe -PathType Leaf) { Hash-Arquivo $plano.Exe } else { 'ausente' }
    if ($atual -eq $plano.SHA) { Escrever-Etapa exe ok 'SHA-256 do executável conferido.' }
    if ($Seco -or $Modo -eq 'seco') { Mostrar-Plano $plano $atual; exit 0 }
    if ($atual -ne $plano.SHA) { throw "Executável ausente ou SHA divergente: $($plano.Exe)" }
    Executar-Versao $plano $Modo -UmaPassagem:$UmaPassagem
    exit 0
} catch {
    [Console]::Error.WriteLine("Erro: $($_.Exception.Message)")
    exit 1
}
