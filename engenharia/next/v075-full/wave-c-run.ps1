# Wave C: runs one cargo command under the heavy-work lock, below-normal priority.
param([Parameter(Mandatory)][string]$Log, [switch]$Release, [Parameter(Mandatory)][string]$Cmd)
$CargoArgs = $Cmd -split '\s+' | Where-Object { $_ }
$ErrorActionPreference='Stop'
$queue='C:\ReC-relatorios\_work\orq'
$lock=Join-Path $queue 'lock-pesado.txt'
if (Test-Path (Join-Path $queue 'pausa-fila.txt')) { throw 'Fila pausada' }
if (Get-Process vodka,SantVi,game_scarlett_master -ErrorAction SilentlyContinue) { throw 'Jogo ativo' }
$f=[IO.File]::Open($lock,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::Read)
$owner="owner=wave-c-next pid=$PID"
try {
 $bytes=[Text.Encoding]::UTF8.GetBytes($owner); $f.Write($bytes,0,$bytes.Length); $f.Dispose()
 (Get-Process -Id $PID).PriorityClass='BelowNormal'
 Set-Location 'S:\Sant-VI-dev\engenharia\next\src'
 $env:CARGO_TARGET_DIR='C:\Sant-VI-dev\Next-build\target'
 $env:RUSTFLAGS='-C target-cpu=native'
 if ($Release) {
  $head=(git rev-parse HEAD).Trim()
  if (git status --porcelain) { throw 'Repositorio nao esta limpo' }
  $env:CARGO_PROFILE_RELEASE_CODEGEN_UNITS='1'
  $env:CARGO_PROFILE_RELEASE_LTO='fat'
  $env:CARGO_PROFILE_RELEASE_OPT_LEVEL='3'
  $env:VODKA_BUILD_ID="sant-next-$head"
 }
 $ErrorActionPreference='Continue'
 & cargo @CargoArgs *>&1 | Tee-Object -FilePath (Join-Path 'S:\Sant-VI-dev\engenharia\next\v075-full' $Log)
 $code=$LASTEXITCODE
 exit $code
} finally {
 $f.Dispose()
 if ((Test-Path -LiteralPath $lock) -and [IO.File]::ReadAllText($lock) -ceq $owner) { [IO.File]::Delete($lock) }
}
