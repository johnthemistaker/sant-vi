$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
[Windows.Forms.Application]::EnableVisualStyles()
$form = [Windows.Forms.Form]::new()
$form.Text = 'Sant Launcher · Partida isolada'
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.ClientSize = [Drawing.Size]::new(460,138)
$texto = [Windows.Forms.Label]::new()
$texto.SetBounds(16,15,430,50)
$texto.Text = "LarpCity · Xbox Series X`nEscolha o progresso para uma nova partida com saves e galeria próprios."
$form.Controls.Add($texto)
foreach ($opcao in @(@('Cópia do meu save','atual',16),@('Save de 70%','70',240))) {
    $b = [Windows.Forms.Button]::new()
    $b.Text = $opcao[0]
    $b.Tag = $opcao[1]
    $b.SetBounds($opcao[2],78,204,38)
    $b.Add_Click({param($sender,$eventArgs) $form.Tag=$sender.Tag; $form.Close()})
    $form.Controls.Add($b)
}
try { [void]$form.ShowDialog(); $modo = $form.Tag } finally { $form.Dispose() }
if (!$modo) { return }
$logDir = Join-Path $PSScriptRoot 'atividade'
[void][IO.Directory]::CreateDirectory($logDir)
$log = Join-Path $logDir ("isolado-{0}-{1}.log" -f (Get-Date -Format 'yyyyMMdd-HHmmss'),$PID)
& pwsh -NoProfile -File (Join-Path $PSScriptRoot 'jogar-fork.ps1') -Versao larpcity-v1-3-0 -Console series-x -Modo partida -SaveIsolado $modo *> $log
if ($LASTEXITCODE) {
    $erro = Get-Content -LiteralPath $log -Tail 2 | Out-String
    [void][Windows.Forms.MessageBox]::Show($erro.Trim(),'Sant Launcher · Partida isolada')
}
