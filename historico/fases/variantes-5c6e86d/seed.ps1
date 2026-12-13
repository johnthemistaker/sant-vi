$ErrorActionPreference='Stop'
$me=Get-Process -Id $PID
$me.PriorityClass='Idle'
$me.ProcessorAffinity=[intptr]3
if(Get-Process vodka,larp,game_scarlett_master,vereda,clancy -ErrorAction Ignore){throw 'closed session required'}
$env:TEMP=$env:TMP="$PSScriptRoot/temp"
python -B -X utf8 "$PSScriptRoot/seed.py"
exit $LASTEXITCODE