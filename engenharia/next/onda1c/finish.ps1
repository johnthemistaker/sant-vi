$ErrorActionPreference='Stop'
$front=$PSScriptRoot
$launcher='C:\Users\joaop\Projetos\Lancador'
Set-Location $front
if(Get-Process 'Sant Launcher',Vereda,vodka,larp,lancador,game_scarlett_master,cargo,rustc -ErrorAction SilentlyContinue){throw 'em uso'}
if(!(Select-String -LiteralPath "$front\release.log" -SimpleMatch 'Finished ')){throw 'release pending'}
if(!(Test-Path "$front\prepared.json")){throw 'unverified'}
if(!(Test-Path "$front\launcher-tests.log") -or !(Select-String -LiteralPath "$front\launcher-tests.log" -SimpleMatch 'test result: ok.')){
    pwsh -NoProfile -File "$launcher\app\compilar.ps1" -Teste *> "$front\launcher-tests.log"
    if($LASTEXITCODE){Get-Content "$front\launcher-tests.log" -Tail 14;throw 'launcher tests'}
}
$matchesTests = [regex]::Match((Get-Content "$front\launcher-tests.log" -Raw),'Running unittests [^\r\n]*\(([^()]+lancador-[a-f0-9]+\.exe)\)')
if(!$matchesTests.Success){throw 'launcher binary'}
$runner=$matchesTests.Groups[1].Value
Set-Location "$launcher\app"
if(Get-Process 'Sant Launcher',Vereda,vodka,larp,lancador,game_scarlett_master,cargo,rustc -ErrorAction SilentlyContinue){throw 'em uso'}
$test=Start-Process -FilePath (Resolve-Path -LiteralPath $runner).Path -WorkingDirectory "$launcher\app" -ArgumentList @('--ignored','edits_survive_tab_changes_and_save_and_restore_on_an_isolated_ini','--test-threads=1') -WindowStyle Hidden -Wait -PassThru -RedirectStandardOutput "$front\launcher-isolated.log" -RedirectStandardError "$front\launcher-isolated.err"
if($test.ExitCode -ne 0 -or !(Select-String -LiteralPath "$front\launcher-isolated.log" -SimpleMatch 'test result: ok. 1 passed')){Get-Content "$front\launcher-isolated.log" -Tail 10;throw 'isolated test'}
Set-Location $front
. "$launcher\procedimento.ps1"
$owner="owner=Sant-Next-Wave1C pid=$PID"
Entrar-Trava $owner $false
try{
    python -I -B "$front\install.py" --install *> "$front\install.log"
    $res=$LASTEXITCODE
    Get-Content "$front\install.log" -Tail 11
    if($res){throw "install $res"}
}finally{Remover-MarcadorProprio $trava $owner}
