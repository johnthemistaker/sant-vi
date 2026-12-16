[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Script,
    [string]$Versao,
    [string]$Config,
    [string]$Modo,
    [string]$Console,
    [ValidateRange(2,4)][int]$IntelXeFG,
    [switch]$IntelXeSS,
    [ValidateSet('anr','uniforme')][string]$FgNativo,
    [ValidateSet('atual','70')][string]$SaveIsolado,
    [ValidateSet('meu','70pct')][string]$PerfilSave,
    [switch]$Seco,
    [ValidateSet('desativado','ativado')][string]$ModoMods
)

# A sessão do lançador usa pipes mesmo quando não há um console visível.
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$OutputEncoding = [Console]::OutputEncoding
$PSStyle.OutputRendering = 'PlainText'
$null = $PSBoundParameters.Remove('Script')
$global:LASTEXITCODE = 0
try {
    & $Script @PSBoundParameters
    $sucesso = $?
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    if (!$sucesso) { exit 1 }
} catch {
    [Console]::Error.WriteLine("Erro: $($_.Exception.Message)")
    exit 1
}
