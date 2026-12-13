#Requires -Version 7.5
[CmdletBinding()]
param([ValidateSet('Seco','Historico','Analisar','Testes')][string]$Modo='Seco')
$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
$src=Join-Path $lab 'src'
$ssd='C:/Sant-VI-dev/fase25-20261212'
$python='C:/Users/joaop/AppData/Local/Programs/Python/Python312/python.exe'
$q='C:/ReC-relatorios/_work/sant-vi-ng-c1-20261205/fila-pesada.ps1'
$rev='c04efd1af7bb841fb01ae1cfa37367b2b8f096a6'
if(Get-Process -Name vodka,vereda,larp,leonida,clancy -ErrorAction SilentlyContinue){throw 'Aguarde o encerramento da partida.'}
if((git -C $src rev-parse HEAD) -ne $rev -or (git -C $src status --porcelain)){throw 'Árvore diferente da entrega.'}
function Invoke-SantOffline([string]$File,[string[]]$Options=@()) {
 & $python -B -X utf8 "$lab/$File" @Options
 if($LASTEXITCODE){throw "Falha no verificador $File."}
}
Push-Location $lab
try {
 switch($Modo) {
  'Seco' {
   Invoke-SantOffline 'check_training.py'
   Invoke-SantOffline 'dry25.py' @('rc25')
  }
  'Historico' {
   Invoke-SantOffline 'check_history.py'
   Invoke-SantOffline 'shelf_model.py'
   Invoke-SantOffline 'results.py'
  }
  'Analisar' {Invoke-SantOffline 'analisar.py'}
  'Testes' {
   if((Get-PSDrive C).Free -lt 5GB){throw 'Espaço insuficiente para repetir os testes.'}
   $id='repeat'+(Get-Date -Format 'yyyyMMddHHmmss')
   if(Test-Path "$ssd/$id.exe"){throw 'Nome de teste ocupado.'}
   $task='& "S:/Sant-VI-dev/fase25-20261212/env.ps1" -Task { $env:LARP_NVPROFILE_READONLY="1"; & "$lab/acceptance.ps1" -Tag '+$id+'; if($LASTEXITCODE){exit $LASTEXITCODE}; & "$lab/checkpso.ps1" -Tag '+$id+' -Batch '+$id+' }'
   & $q -Frente I -Nome $id -Dir $src -Saida "$lab/logs" -TargetDir "$lab/target" -Comando $task
   if($LASTEXITCODE){throw "Falha no teste $id."}
  }
 }
} finally {Pop-Location}
