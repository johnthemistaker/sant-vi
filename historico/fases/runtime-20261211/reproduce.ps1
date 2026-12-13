[CmdletBinding()]
param([ValidateSet('Audit','Build','Checks','AB','Pairs','Heaps','Package')][string]$Mode='Audit')
$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
$dev='C:/Sant-VI-dev/runtime-20261211'
$expected='3ebf188afbcecbce7f0cce92e796d2a3874000ef'
if((git -C "$lab/src" rev-parse HEAD) -ne $expected -or (git -C "$lab/src" status --porcelain)){throw 'wrong tree'}
git -C "$lab/src" diff --check 8edf6cd HEAD
if($LASTEXITCODE){throw 'diff check'}
if($Mode -eq 'Audit') {
 python -X utf8 -B "$lab/audit.py"
 if($LASTEXITCODE){throw 'audit failed'}
 return
}
if((Get-PSDrive C).Free -lt 3GB -or (Get-PSDrive S).Free -lt 12GB){throw 'insufficient disk space'}
if(Get-Process vodka,vereda,clancy,larp,lancador -ErrorAction SilentlyContinue){throw 'occupied'}
$env:SANT_RUNTIME=$lab
$env:SANT_PRIVATE=$dev
$env:SANT_MODE=$Mode
$env:SANT_TAG="run-$Mode-"+(Get-Date -Format 'yyyyMMdd-HHmmss-fff')
$queue='C:/ReC-relatorios/_work/sant-vi-ng-c1-20261205/fila-pesada.ps1'
& $queue -Frente I -Nome $env:SANT_TAG -Dir "$lab/src" -Comando '& "$env:SANT_RUNTIME/inside.ps1"' -Saida "$lab/logs" -TargetDir "$lab/target"
exit $LASTEXITCODE

