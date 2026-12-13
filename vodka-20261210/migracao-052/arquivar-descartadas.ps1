$ErrorActionPreference = 'Stop'
if (Get-Process vodka,larp,clancy,cargo,rustc -ErrorAction SilentlyContinue) { throw 'Host em uso' }
$expected = 'C:\Sant-VI-dev\vodka-20261210\instancias'
$root = (Resolve-Path -LiteralPath $expected).Path
if ($root -ne $expected -or ((Get-Item -LiteralPath $root).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'Raiz inesperada'
}
$dest = Join-Path $PSScriptRoot 'descartadas-0415'
[void][IO.Directory]::CreateDirectory($dest)
$tools = 'C:/ReC-relatorios/_work/organizacao-disco-20261205'
$names = 'profunda-opt','profunda-politicas','profunda-pool','profunda-rtfix','profunda-shadows'
foreach ($name in $names) {
    $src = Join-Path $root $name
    if (!(Test-Path -LiteralPath $src)) { continue }
    $item = Get-Item -LiteralPath $src
    if ($item.FullName -ne $src -or $item.Parent.FullName -ne $root -or
        ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        (Get-ChildItem -LiteralPath $src -Recurse -Force -Attributes ReparsePoint | Select-Object -First 1)) {
        throw "Redirecionamento em $src"
    }
    $children = @(Get-ChildItem -LiteralPath $src -Force | Select-Object -ExpandProperty Name)
    if (Compare-Object ($children | Sort-Object) @('bin','origem.json')) { throw "Conteúdo inesperado em $src" }
    $zip = Join-Path $dest "$name.zip"
    & python -I -X utf8 "$tools/arquivar.py" $src $zip --modo zip --registro (Join-Path $dest 'registro.tsv')
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    & python -I -X utf8 "$tools/verificar_zip_direto.py" $zip
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    & python -I -X utf8 "$tools/conferir_origem.py" $src $zip
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    if ((Resolve-Path -LiteralPath $src).Path -ne $src -or (Get-ChildItem -LiteralPath $src -Recurse -Force -Attributes ReparsePoint | Select-Object -First 1)) {
        throw "A origem mudou antes da remoção: $src"
    }
    Remove-Item -LiteralPath $src -Recurse -Force
    "Removida do SSD e preservada em $zip"
}
exit 0
