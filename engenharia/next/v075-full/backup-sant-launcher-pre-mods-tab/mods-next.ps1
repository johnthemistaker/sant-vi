# Executar-Passagem remove as variáveis LARP_* herdadas antes de aplicar este plano.
function Definir-ModsNext([System.Collections.IDictionary]$Ambiente, [string]$Pasta,
                          [ValidateSet('desativado','ativado')][string]$ModoMods = 'desativado') {
    if ($ModoMods -eq 'ativado') {
        if (!(Test-Path -LiteralPath $Pasta -PathType Container)) {
            throw "Pasta de Mods / Trainer não encontrada: $Pasta. Instale o trainer ou selecione Desativado."
        }
        if (!(Get-ChildItem -LiteralPath $Pasta -File -Force | Where-Object Extension -In '.dll','.asi' | Select-Object -First 1)) {
            throw "Nenhum arquivo .dll ou .asi em $Pasta. Instale o trainer ou selecione Desativado."
        }
        $Ambiente.Remove('LARP_NO_MODS')
        $Ambiente['LARP_MODS_DIR'] = $Pasta
        Write-Host "Mods / Trainer: ativado (LARP_MODS_DIR=$Pasta)"
    } else {
        $Ambiente.Remove('LARP_MODS_DIR')
        $Ambiente['LARP_NO_MODS'] = '1'
        Write-Host 'Mods / Trainer: desativado (LARP_NO_MODS=1)'
    }
}
