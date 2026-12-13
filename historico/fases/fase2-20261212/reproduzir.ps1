#Requires -Version 7.5
param([ValidateSet('Auditar','CPU','CPUBase','Final','Pacote','Seco','Dados')][string]$Modo='Auditar')
$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
$env:F2_LAB=$lab
$env:F2_MODO=$Modo
$env:F2_TAG="F2-$Modo-"+(Get-Date -Format yyyyMMdd-HHmmss-fff)
if((git -C "$lab/src" rev-parse HEAD) -ne '9d90fec28b803b53b115f2bcd6a392302dd454e8' -or (git -C "$lab/src" status --porcelain)){throw 'Revisão ou estado de trabalho divergente'}
if(Get-Process vodka,vereda,clancy,larp,lancador -ErrorAction SilentlyContinue){throw 'Máquina em uso'}
$queue='C:/ReC-relatorios/_work/sant-vi-ng-c1-20261205/fila-pesada.ps1'
& $queue -Frente I -Nome $env:F2_TAG -Dir "$lab/src" -Comando '& "$env:F2_LAB/rodada.ps1"' -Saida "$lab/logs" -TargetDir "$lab/target"
exit $LASTEXITCODE
