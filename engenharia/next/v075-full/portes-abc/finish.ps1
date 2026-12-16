$ErrorActionPreference='Stop'
$root='S:\Sant-VI-dev\engenharia\next'
$target=Join-Path $root 'temp\build-abc-20261216'
$expected='S:\Sant-VI-dev\engenharia\next\temp\build-abc-20261216'
Set-Location (Join-Path $root 'src')
$env:CARGO_TARGET_DIR=$target
$env:PYTHONDONTWRITEBYTECODE='1'
$resolved=(Resolve-Path -LiteralPath $target -ErrorAction Stop).ProviderPath
if($resolved -cne $expected -or ((Get-Item -LiteralPath $resolved).Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Diretório temporário inesperado'}
if((Get-ChildItem -LiteralPath $resolved -Force -Recurse -Attributes ReparsePoint | Measure-Object).Count -ne 0){throw 'Junção no diretório temporário'}
if((Get-FileHash -Algorithm SHA256 -LiteralPath "$resolved\release\SantVi.exe").Hash -ne (Get-FileHash -Algorithm SHA256 -LiteralPath 'C:\Sant-VI-dev\Sant-VI-Next\bin\SantVi.exe').Hash){throw 'Executável divergente'}
if((git rev-parse HEAD) -ne (Get-Content "$PSScriptRoot/commit.txt" -Raw).Trim()){throw 'HEAD divergente'}
foreach ($pair in @(@('before','after'),@('preserved-before','preserved-after'))) {
 if((Get-FileHash -LiteralPath "$PSScriptRoot/$($pair[0]).json").Hash -ne (Get-FileHash -LiteralPath "$PSScriptRoot/$($pair[1]).json").Hash){throw "Divergência em $pair"}
}
$bytes=(Get-ChildItem -LiteralPath $resolved -Recurse -File -Force |Measure-Object -Property Length -Sum).Sum
Remove-Item -LiteralPath $resolved -Recurse -Force -ErrorAction Stop
if(Test-Path -LiteralPath $resolved){throw 'Diretório temporário ainda presente'}
Write-Output "Removido $resolved ($bytes bytes)"
python "$PSScriptRoot/receipt.py"
if($LASTEXITCODE -ne 0){throw 'Falha no recibo'}
