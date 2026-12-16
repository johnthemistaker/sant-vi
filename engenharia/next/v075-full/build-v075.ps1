$ErrorActionPreference='Stop'
$queue='C:\ReC-relatorios\_work\orq'
$lock=Join-Path $queue 'lock-pesado.txt'
if (Test-Path (Join-Path $queue 'pausa-fila.txt')) { throw 'Fila pausada' }
if (Get-Process cargo,rustc,cl,link,vodka,SantVi,game_scarlett_master -ErrorAction SilentlyContinue) { throw 'Processo pesado ativo' }
$f=[IO.File]::Open($lock,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::Read)
$owner="owner=build-next-v075 pid=$PID"
try {
 $bytes=[Text.Encoding]::UTF8.GetBytes($owner); $f.Write($bytes); $f.Dispose()
 (Get-Process -Id $PID).PriorityClass='BelowNormal'
 Set-Location 'S:\Sant-VI-dev\engenharia\next\src'
 if (git status --porcelain) { throw 'Repositório não está limpo' }
 $head=(git rev-parse HEAD).Trim()
 if ($head -ne 'dacc6c0547bde89cf63e8272e2cabfffef78cfa2') { throw 'HEAD mudou' }
 $env:CARGO_TARGET_DIR='C:\Sant-VI-dev\Next-build\target'
 $env:RUSTFLAGS='-C target-cpu=native'
 $env:CARGO_PROFILE_RELEASE_CODEGEN_UNITS='1'
 $env:CARGO_PROFILE_RELEASE_LTO='fat'
 $env:CARGO_PROFILE_RELEASE_OPT_LEVEL='3'
 $env:VODKA_BUILD_ID="sant-next-$head"
 $ErrorActionPreference='Continue'
 cargo build --locked --offline --release -p larp --bin SantVi -j 4 *>&1 | Tee-Object -FilePath 'S:\Sant-VI-dev\engenharia\next\v075-full\release.log'
 $code=$LASTEXITCODE
 if ($code -ne 0) { exit $code }
} finally {
 $f.Dispose()
 if ((Test-Path -LiteralPath $lock) -and [IO.File]::ReadAllText($lock) -ceq $owner) { [IO.File]::Delete($lock) }
}
