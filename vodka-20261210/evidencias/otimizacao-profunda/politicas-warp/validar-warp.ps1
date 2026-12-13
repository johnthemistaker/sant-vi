$ErrorActionPreference = 'Stop'
$front = $PSScriptRoot
$env:TEMP = 'S:\Sant-VI-dev\vodka-20261210\temp'
$env:TMP = $env:TEMP
$newest = Get-ChildItem -LiteralPath (Join-Path $env:CARGO_TARGET_DIR 'release/build') -Directory -Filter 'larp-gpu-*' |
    ForEach-Object { Get-Item -LiteralPath (Join-Path $_.FullName 'out/larp_d3d12ma.lib') -ErrorAction SilentlyContinue } |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (!$newest) { throw 'Biblioteca da candidata não encontrada' }
$vswhere = 'C:/Program Files (x86)/Microsoft Visual Studio/Installer/vswhere.exe'
$vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath -nologo
$env:PATH = (Split-Path $vswhere -Parent) + [IO.Path]::PathSeparator + $env:PATH
& (Join-Path $vs 'Common7/Tools/Launch-VsDevShell.ps1') -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
$binary = Join-Path $front 'texheap-trim-warp.exe'
& cl.exe /nologo /std:c++17 /EHsc /MD "/Fo$front/texheap-trim-warp.obj" "/Fe$binary" (Join-Path $front 'testar-texheap.cpp') $newest.FullName d3d12.lib dxgi.lib
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $binary
exit $LASTEXITCODE
