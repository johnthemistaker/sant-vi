$ErrorActionPreference='Stop'
$w=$PSScriptRoot
$l='C:\Users\joaop\Projetos\Lancador'
$n='C:\Sant-VI-dev\Sant-VI-Next'
$env:TEMP=$env:TMP="$w\temp"
if(Get-Process -Name 'Sant Launcher',Vereda,SantVi,vodka,lancador,game_scarlett_master -ErrorAction Ignore){throw 'Arquivos em uso'}
(Get-Process -Id $PID).PriorityClass='BelowNormal'
$env:RUST_TEST_THREADS='2'
Set-Location $l
& pwsh -NoProfile -ExecutionPolicy Bypass -File "$l\app\compilar.ps1" -Validar *> "$w\logs\launcher-tests.log"
if ($LASTEXITCODE) {Get-Content "$w\logs\launcher-tests.log" -Tail 45;throw 'launcher'}
Get-Content "$w\logs\launcher-tests.log" -Tail 7
if ((Get-FileHash -LiteralPath "$l\Sant Launcher.exe").Hash -cne (Get-FileHash -LiteralPath "$l\app\target\release\lancador.exe").Hash) {throw 'launcher hash'}
$run = (Get-ChildItem -LiteralPath "$l\app\target\release\deps" -Filter 'lancador-*.exe'|Sort-Object LastWriteTime -Descending|Select-Object -First 1).FullName
$test=Start-Process -FilePath $run -ArgumentList @('--ignored','--exact','ui::screens::settings::organization_tests::edits_survive_tab_changes_and_save_and_restore_on_an_isolated_ini') -WorkingDirectory $l -RedirectStandardOutput "$w\logs\launcher-isolated.log" -RedirectStandardError "$w\logs\launcher-isolated.err" -PassThru -Wait -WindowStyle Hidden
Get-Content "$w\logs\launcher-isolated.log" -Tail 6
if($test.ExitCode -or !(Select-String -Path "$w\logs\launcher-isolated.log" -SimpleMatch '1 passed; 0 failed')){throw 'isolated test'}
