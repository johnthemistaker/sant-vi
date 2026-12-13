#Requires -Version 7.5
$ErrorActionPreference='Stop'
. 'C:\Users\joaop\Projetos\Lancador\procedimento.ps1'
Confirmar-PCDisponivel
$project='C:\Users\joaop\Projetos'
$base="$project\CNF-v1.2.4"
$sant="$project\Sant-VI"
$saveTarget="$base\Larp-teste\data\7952987A\saves"
$tools="$sant\ReC-relatorios\_work\organizacao-disco-20261205"
$dest='S:\Backup-Sant-VI\20261210'
$journal="$PSScriptRoot\arquivo.tsv"
$complete="$PSScriptRoot\arquivos-removidos.tsv"
Confirmar-Caminho $dest
[void][IO.Directory]::CreateDirectory($dest)
$items=[ordered]@{
  'fork-clancy-1.6.2'="$sant\forks\clancy-1.6.2"
  'fork-larpcity-1.3.0'="$sant\forks\larpcity-1.3.0"
  'fork-vodka-0.4.8'="$sant\forks\vodka-0.4.8"
  'cnf-1.2.4-cache-sombra'="$base\cache-sombra"
  'cnf-1.2.4-origem'="$base\origem"
  'cnf-1.2.3-agua-origem'="$sant\laboratorio\origem"
  'cnf-1.2.3-agua-pacote-oficial'="$sant\laboratorio\pacote-oficial"
  'cnf-1.2.3-agua-medicoes'="$sant\laboratorio\medicoes"
}
function Get-Links([string]$path) {
  foreach($entry in Get-ChildItem -LiteralPath $path -Force) {
      if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) { $entry }
      elseif ($entry.PSIsContainer) { Get-Links $entry.FullName }
  }
}
$failed = @(Get-Content -LiteralPath "$PSScriptRoot/arquivo-falhas.tsv" | ForEach-Object { ($_ -split [char]9)[0] })
foreach($e in $items.GetEnumerator()) {
  Confirmar-PCDisponivel
  $src=[IO.Path]::GetFullPath($e.Value)
  if ($src -cne $e.Value -or !$src.StartsWith($project + '\',[StringComparison]::OrdinalIgnoreCase)) {throw "Origem fora da lista: $src"}
  if ($src -notin $failed -or !(Test-Path -LiteralPath $src)) {continue}; Confirmar-Caminho $src
  $allowed=if($e.Key -like 'fork-*'){"$src\data\7952987A\saves"}else{''}
  $zip="$dest\$($e.Key).zip"
  try {
    foreach($link in @(Get-Links $src)) {
       if ($link.FullName -ine $allowed -or $link.LinkType -ne 'Junction' -or $link.ResolveLinkTarget($true).FullName -ine $saveTarget) {throw "Junção inesperada: $($link.FullName)"}
    }
    & python -I -X utf8 "$PSScriptRoot\arquivar-data-local.py" $src $zip --modo zip --registro $journal
    if ($LASTEXITCODE -ne 0) {throw 'Falha ao arquivar'}
    & python -I -X utf8 "$tools\verificar_zip_direto.py" $zip
    if ($LASTEXITCODE -ne 0) {throw 'Falha na releitura do ZIP'}
    & python -I -X utf8 "$tools\conferir_origem.py" $src $zip
    if ($LASTEXITCODE -ne 0) {throw 'Falha na conferência da origem'}
    if ($src -notin $failed -or !(Test-Path -LiteralPath $src)) {continue}; Confirmar-Caminho $src
    foreach($link in @(Get-Links $src)) {
        if ($link.FullName -ine $allowed -or $link.LinkType -ne 'Junction' -or $link.ResolveLinkTarget($true).FullName -ine $saveTarget) {throw "Junção nova ou alterada: $($link.FullName)"}
        [IO.Directory]::Delete($link.FullName,$false)
    }
    if (@(Get-Links $src).Count) {throw 'Restaram links na origem'}
    Remove-Item -LiteralPath $src -Force -Recurse
    if(Test-Path -LiteralPath $src){throw 'Origem ainda presente'}
    "$src	$zip" | Add-Content -LiteralPath $complete -Encoding utf8
  } catch {
    "$src	$zip	$($_.Exception.Message)" | Add-Content -LiteralPath "$PSScriptRoot/arquivo-retentativa-falhas.tsv" -Encoding utf8
    Write-Warning "$src - $($_.Exception.Message)"
  }
}
exit 0

