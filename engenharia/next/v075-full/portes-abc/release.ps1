$ErrorActionPreference='Stop'
$queue='C:\ReC-relatorios\_work\orq'
$lock=Join-Path $queue 'lock-pesado.txt'
if (Test-Path (Join-Path $queue 'pausa-fila.txt')) { throw 'Fila pausada' }
if (Get-Process cargo,rustc,cl,link,vodka,SantVi,game_scarlett_master -ErrorAction SilentlyContinue) { throw 'Processo pesado ativo' }
$f=[IO.File]::Open($lock,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::Read)
$owner="owner=build-next-abc pid=$PID"
try {
 $bytes=[Text.Encoding]::UTF8.GetBytes($owner); $f.Write($bytes); $f.Dispose()
 (Get-Process -Id $PID).PriorityClass='BelowNormal'
 Set-Location 'S:\Sant-VI-dev\engenharia\next\src'
 if (git status --porcelain) { throw 'Repositório não está limpo' }
 $head=(git rev-parse HEAD).Trim()
 if ($head -ne (Get-Content "$PSScriptRoot/commit.txt" -Raw).Trim()) {throw 'HEAD mudou'}
 if ((git branch --show-current) -ne 'sant/v075-full') {throw 'branch mudou'}
 & pwsh -NoProfile -File "$PSScriptRoot/run.ps1" release 'build --offline --locked --release -p larp --bin SantVi'
 if ($LASTEXITCODE -ne 0) {throw "cargo terminou com $LASTEXITCODE"}
} finally {
 $f.Dispose()
 if ((Test-Path -LiteralPath $lock) -and [IO.File]::ReadAllText($lock) -ceq $owner) { [IO.File]::Delete($lock) }
}
