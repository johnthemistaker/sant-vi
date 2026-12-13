param([ValidateRange(1,90)][int]$Inicio=1,[ValidatePattern('^(A|B|40)(,(A|B|40))*$')][string]$Ordem='A,A,B',[switch]$NaFila)
$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
$env:TEMP=$env:TMP="$lab/temp"
$env:LARP_NVPROFILE_READONLY='1'
$env:PYTHONDONTWRITEBYTECODE='1'
if(!$NaFila){
 $q='C:/ReC-relatorios/_work/sant-vi-ng-c1-20261205/fila-pesada.ps1'
 $command='& ./bateria.ps1 -NaFila -Inicio '+$Inicio+' -Ordem "'+$Ordem+'"'
 & $q -Frente I -Nome "percursos-$Inicio" -Dir $lab -Saida "$lab/logs" -TargetDir "$lab/target" -DuracaoMaxMin 60 -Comando $command
 exit $LASTEXITCODE
}
foreach($perfil in $Ordem.Split(',')){
 if(Get-Process -Name vodka,clancy,larp,game_scarlett_master,vereda -ErrorAction SilentlyContinue){throw 'ocupado'}
 $prefix=if($perfil -eq 'B'){'sant-control'}else{'s3'}
 $run=$prefix+'-replay'+$Inicio.ToString('00')
 Write-Output "Percurso $run | $perfil"
 python -B -X utf8 replay_local.py $run $perfil
 if($LASTEXITCODE){exit $LASTEXITCODE}
 $Inicio++
}
