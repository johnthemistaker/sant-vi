param([ValidateRange(7,13)][int]$Primeiro=7,[ValidateRange(0,2)][int]$Validas=0)
$ErrorActionPreference='Stop'
$home3='C:\Sant-VI-dev\fase3-20261212\sessoes'
$redone=0
foreach($seq in $Primeiro..13) {
 $arm=if($Validas -lt 2){'A'}else{'B'}
 $name=if($arm -eq 'A'){'s3-replay'+$seq.ToString('00')}else{'sant-control-replay'+$seq.ToString('00')}
 if((Test-Path "$home3/$name") -or (Get-PSDrive C).Free -lt 6.48GB){throw 'preflight'}
 if(Get-Process -Name vodka,vereda,clancy,larp,game_scarlett_master -ErrorAction SilentlyContinue){throw 'occupied'}
 Write-Output "START $name $arm"
 python -B -X utf8 replay_local.py $name $arm
 $code=$LASTEXITCODE
 if ($code -eq 0) {
  $Validas++
  if($Validas -eq 3){break}
  if($Validas -eq 1){continue}
 } elseif ($code -eq 3) {
  $r=Get-Content "$home3/$name/logs/route-result.json" -Raw |ConvertFrom-Json
  if($r.ok -or $r.reason -notin 'parking_obstacle','wrong_cross','missed_workshop','exit_obstacle','no_landmark_progress','missed_gate','steering_limit','wrong_parking','wrong_deck','path_quality'){throw 'safety stop'}
  $redone++
  if($redone -gt 2){throw 'route rejections'}
 } else {throw "execution $code"}
 & ./archive-own.ps1 -Name $name
 if($LASTEXITCODE){throw 'cache archive'}
}
if($Validas -ne 3){throw 'incomplete'}
python -B comparar_fita.py
