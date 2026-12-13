#Requires -Version 7.5
$ErrorActionPreference = 'Stop'
if (Get-Process vodka,clancy,larp,cargo,rustc -ErrorAction SilentlyContinue) { throw 'Host em uso' }
$queue = 'C:/ReC-relatorios/_work/sant-vi-ng-c1-20261205/fila-pesada.ps1'
$cmd = "& '$PSScriptRoot/aquecer-clancy.ps1' -PrepararMinutos 600"
& $queue -Frente VODKA -Nome migracao052-clancy-longo -Dir $PSScriptRoot -Saida $PSScriptRoot -TargetDir 'S:/Sant-VI-dev/vodka-20261210/target-vo052' -EsperaMaxMin 10 -DuracaoMaxMin 610 -Comando $cmd
exit $LASTEXITCODE
