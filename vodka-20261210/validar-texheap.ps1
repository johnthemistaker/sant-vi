$ErrorActionPreference = 'Stop'
$front = $PSScriptRoot
$env:TEMP = Join-Path $front 'temp'
$env:TMP = $env:TEMP
$newest = Get-ChildItem -LiteralPath (Join-Path $front 'target/release/build') -Directory -Filter 'larp-gpu-*' |
    ForEach-Object { Get-Item -LiteralPath (Join-Path $_.FullName 'out/larp_d3d12ma.lib') -ErrorAction SilentlyContinue } |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (!$newest) { throw 'Biblioteca da sonda não encontrada' }
$vswhere = 'C:/Program Files (x86)/Microsoft Visual Studio/Installer/vswhere.exe'
$vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath -nologo
$devShell = Join-Path $vs 'Common7/Tools/Launch-VsDevShell.ps1'
$env:PATH = (Split-Path $vswhere -Parent) + [IO.Path]::PathSeparator + $env:PATH
& $devShell -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
$capture = Join-Path $front 'evidencias'
$binary = Join-Path $capture 'texheap-warp.exe'
& cl.exe /nologo /std:c++17 /EHsc /MD "/Fo$capture/texheap-warp.obj" "/Fe$binary" (Join-Path $front 'validar-texheap.cpp') $newest.FullName d3d12.lib dxgi.lib
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $binary
exit $LASTEXITCODE

