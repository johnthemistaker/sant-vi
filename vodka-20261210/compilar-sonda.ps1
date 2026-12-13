$ErrorActionPreference = 'Stop'
if (Get-Process -Name vodka,larp,leonida,'sant-vi-ng*',cargo,rustc -ErrorAction SilentlyContinue) { throw 'Runtime ou build em uso' }
$front = $PSScriptRoot
$env:CARGO_HOME = Join-Path $front 'cargo-home'
$env:TEMP = Join-Path $front 'temp'
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Force -Path $env:TEMP, ($env:CARGO_HOME + '\registry') | Out-Null
$registry = 'C:/Users/joaop/.cargo/registry'
foreach ($folder in 'cache','index') {
    robocopy (Join-Path $registry $folder) (Join-Path $env:CARGO_HOME "registry/$folder") /E /XJ /R:1 /W:1 /NFL /NDL /NJH /NJS /NP
    if ($LASTEXITCODE -ge 8) { throw "Falha ao semear o Cargo ($folder): $LASTEXITCODE" }
}
$repo = Join-Path $front 'src'
Push-Location -LiteralPath $repo
try {
    & 'C:/Users/joaop/.cargo/bin/cargo.exe' build --locked --offline --release -p larp --bin vodka
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
