param([ValidateSet('01','02','03')][string]$ProfileId,[switch]$DryRun)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$env:TEMP=$env:TMP=Join-Path (Split-Path -Parent $root) 'temporarios'
$env:S3PY='C:/Users/joaop/AppData/Local/Programs/Python/Python312/python.exe'
if($DryRun){ & $env:S3PY -E -s -X utf8 -B "$PSScriptRoot/launch.py" $ProfileId --dry-run;exit $LASTEXITCODE }
$env:S3PROFILE=$ProfileId
$dir=Join-Path (Split-Path -Parent $root) 'partida'
$task='& { if(Get-Process -Name vodka,clancy,larp,vereda,game_scarlett_master -ErrorAction SilentlyContinue){throw "Outra instancia aberta"}; & $env:S3PY -E -s -X utf8 -B ./launch.py $env:S3PROFILE }'
Write-Host "Sant-VI 3 P0 eab701c experimental / $ProfileId | Progresso privado em C: - verificando arquivos e aguardando a fila privada. Mantenha esta janela aberta."
& "$PSScriptRoot/fila-pesada.ps1" -Frente I -Nome "Sant3-P0-$ProfileId" -Dir $PSScriptRoot -Comando $task -Saida "$dir/fila" -TargetDir "$dir/target"
exit $LASTEXITCODE
