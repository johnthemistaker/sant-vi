param([ValidateSet('01','02')][string]$ProfileId,[switch]$DryRun)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$env:TEMP=$env:TMP=Join-Path $root "perfis/$ProfileId/temporarios"
$env:S3PY='C:/Users/joaop/AppData/Local/Programs/Python/Python312/python.exe'
$queue=Join-Path $root 'Jogar/suporte/fila-pesada.ps1'
if(!$DryRun -and (Get-Process -Name vodka,clancy,larp,vereda,game_scarlett_master,leonida -ErrorAction SilentlyContinue)){
 throw "Salve e feche a partida e o launcher antes de iniciar o perfil otimizado."
}
$late=Get-Item -LiteralPath (Join-Path $root 'Jogar/bin/latewarp/nvngx_latewarp.dll')
$sig=Get-AuthenticodeSignature -LiteralPath $late.FullName
if($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Thumbprint -ne '7B7B0B6697AFB438CF6F65A155F00E86676FB186' -or $late.Length -ne 931952 -or $late.VersionInfo.FileVersion -ne '310,7,0,0' -or (Get-FileHash -LiteralPath $late.FullName).Hash -ne '4CD075C1602458F731480DB39C8C84965FB15C36E77C5ECC3304A6C199A893D2'){throw 'Componente NVIDIA Latewarp nao verificado.'}

$env:S3_OPT_ADAPTER = (Get-CimInstance Win32_VideoController | Where-Object { $_.PNPDeviceID -like 'PCI\VEN_10DE*' -and $_.DriverVersion } | ForEach-Object { "$($_.Name)|$($_.DriverVersion)" } | Sort-Object) -join ','
if(!$env:S3_OPT_ADAPTER){throw "GPU NVIDIA ou driver nao identificado."}
if($DryRun){ & $env:S3PY -I -X utf8 -B "$PSScriptRoot/launch.py" $ProfileId --dry-run;exit $LASTEXITCODE }
$env:S3PROFILE=$ProfileId
$dir=Join-Path $root "perfis/$ProfileId"
$task='& { if(Get-Process -Name vodka,clancy,larp,vereda,game_scarlett_master,leonida -ErrorAction SilentlyContinue){throw "Outra instancia aberta"}; & $env:S3PY -I -X utf8 -B ./launch.py $env:S3PROFILE }'
Write-Host "Sant-VI 3.2 | a1f94ef | $ProfileId | 40 FPS, DLSS Quality K, FG off | NVML/GPM 250 ms"
Write-Host "Save privado em $dir. Verificando arquivos. Mantenha a janela aberta."
& $queue -Frente I -Nome "Sant-a1f94ef-$ProfileId" -Dir $PSScriptRoot -Comando $task -Saida "$dir/fila" -TargetDir "$dir/target"
exit $LASTEXITCODE
