param([ValidateSet('01','02','03','04','05')][string]$ProfileId,[switch]$DryRun)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$env:TEMP=$env:TMP=Join-Path $root "perfis/$ProfileId/temporarios"
$env:S3PY='C:/Users/joaop/AppData/Local/Programs/Python/Python312/python.exe'
$queue=Join-Path $root 'Jogar/suporte/fila-pesada.ps1'
if(!$DryRun -and (Get-Process -Name vodka,clancy,larp,vereda,game_scarlett_master,leonida -ErrorAction SilentlyContinue)){
 throw "Salve e feche a partida e o launcher antes de iniciar o perfil otimizado."
}
$env:S3_OPT_ADAPTER = (Get-CimInstance Win32_VideoController | Where-Object { $_.PNPDeviceID -like 'PCI\VEN_10DE*' -and $_.DriverVersion } | ForEach-Object { "$($_.Name)|$($_.DriverVersion)" } | Sort-Object) -join ','
if(!$env:S3_OPT_ADAPTER){throw "GPU NVIDIA ou driver nao identificado."}
if($DryRun){ & $env:S3PY -I -X utf8 -B "$PSScriptRoot/launch.py" $ProfileId --dry-run;exit $LASTEXITCODE }
$env:S3PROFILE=$ProfileId
$dir=Join-Path $root "perfis/$ProfileId"
$task='& { if(Get-Process -Name vodka,clancy,larp,vereda,game_scarlett_master,leonida -ErrorAction SilentlyContinue){throw "Outra instancia aberta"}; & $env:S3PY -I -X utf8 -B ./launch.py $env:S3PROFILE }'
Write-Host "Sant-VI 3.2 | 0175fa2 | $ProfileId | 40 FPS, DLSS Quality K, FG off | NVML/GPM 250 ms"
Write-Host "Save privado em $dir. Verificando arquivos. Mantenha a janela aberta."
& $queue -Frente I -Nome "Sant-0175fa2-$ProfileId" -Dir $PSScriptRoot -Comando $task -Saida "$dir/fila" -TargetDir "$dir/target"
exit $LASTEXITCODE
