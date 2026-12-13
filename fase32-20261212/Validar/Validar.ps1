param([ValidateSet('Offline','Manual','Replay')][string]$Modo='Offline',
      [ValidateSet('A','B0','B','PSO','CPU','Mem','Trace')][string]$Braco='B')
$ErrorActionPreference='Stop'
$root=$PSScriptRoot
$env:OPENBLAS_NUM_THREADS='1'
$env:S31_PY='C:\Users\joaop\AppData\Local\Programs\Python\Python312\python.exe'
if($Modo -eq 'Offline'){
 & $env:S31_PY -B -E -X utf8 "$root/suporte/verify.py" --offline
 exit $LASTEXITCODE
}
if((Resolve-Path -LiteralPath $root).ProviderPath -ine 'C:\Sant-VI-dev\Validar-5c6e86d'){throw 'A execução requer a cópia isolada em C.'}
if((Get-Process -Name vodka,game_scarlett_master,larp,vereda,clancy -ErrorAction Ignore) -or (Test-Path C:/ReC-relatorios/_work/orq/lock-pesado.txt)){throw 'Máquina ocupada'}
$env:S31_ARM=$Braco
$env:S31_OP='--'+$Modo.ToLowerInvariant()
$task='& { if(Get-Process -Name vodka,game_scarlett_master,larp,vereda,clancy -ErrorAction Ignore){throw "Máquina ocupada"}; & $env:S31_PY -E -B -X utf8 ./verify.py $env:S31_OP $env:S31_ARM }'
& "$root/suporte/fila-pesada.ps1" -Frente I -Nome "Sant32-$Modo-$Braco" -Dir "$root/suporte" -Saida "$root/fila" -TargetDir "$root/target" -Comando $task
exit $LASTEXITCODE
