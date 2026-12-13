param([ValidateSet('02')][string]$ProfileId,[switch]$DryRun)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$env:TEMP=$env:TMP=Join-Path (Split-Path -Parent $root) 'temporarios'
$env:S3PY='C:/Users/joaop/AppData/Local/Programs/Python/Python312/python.exe'
$queue=Join-Path (Split-Path -Parent $root) 'Jogar/suporte/fila-pesada.ps1'
if(!$DryRun -and (Get-Process -Name vodka,clancy,larp,vereda,game_scarlett_master,leonida -ErrorAction SilentlyContinue)){
 throw "Salve e feche a partida e o launcher antes de iniciar o perfil otimizado."
}
$env:S3_OPT_ADAPTER = (Get-CimInstance Win32_VideoController | Where-Object { $_.PNPDeviceID -like 'PCI\VEN_10DE*' -and $_.DriverVersion } | ForEach-Object { "$($_.Name)|$($_.DriverVersion)" } | Sort-Object) -join ','
if(!$env:S3_OPT_ADAPTER){throw "GPU NVIDIA ou driver nao identificado."}
if($DryRun){ & $env:S3PY -I -X utf8 -B "$PSScriptRoot/launch-gpu.py" $ProfileId --dry-run;exit $LASTEXITCODE }
$env:S3PROFILE=$ProfileId
$dir=Join-Path (Split-Path -Parent $root) 'partida'
$task='& { if(Get-Process -Name vodka,clancy,larp,vereda,game_scarlett_master,leonida -ErrorAction SilentlyContinue){throw "Outra instancia aberta"}; & $env:S3PY -I -X utf8 -B ./launch-gpu.py $env:S3PROFILE }'
Write-Host "Sant-VI 3 P0 eab701c otimizado 40 FPS + GPU NVML (250 ms) | PSO persistente, Copy Order e Watch Sweep / $ProfileId | Progresso privado em C: - verificando arquivos e aguardando a fila privada. Mantenha esta janela aberta."
if(!(Test-Path "$PSScriptRoot/nv-sample.py")){throw "Coletor ausente"}
Write-Host "Coleta automatica em C:\Sant-VI-dev\manual-eab701c\partida\sessoes (gpu-opt-02)."
& $queue -Frente I -Nome "Sant3-P0-GPU-$ProfileId" -Dir $PSScriptRoot -Comando $task -Saida "$dir/fila" -TargetDir "$dir/target"
exit $LASTEXITCODE
