$ErrorActionPreference='Stop'
$log=Get-ChildItem -LiteralPath $PSScriptRoot -Filter 'pso-revisto-*.log' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if(!$log){throw 'Build revisto sem log'}
$lines=Get-Content -LiteralPath $log.FullName -Raw
if($lines -notmatch '\[fila-cmd\] código 0' -or $lines -notmatch 'slow_graphics_round_trip_rejects_invalid_and_keeps_only_the_slowest \.\.\. ok' -or $lines -notmatch 'residency_preserves_success_and_retries_only_for_demand \.\.\. ok'){throw 'Build ou testes revisados ainda não confirmados'}
if(!(Test-Path -LiteralPath "$PSScriptRoot/cache-liberacao.json")){
  & pwsh -NoProfile -File "$PSScriptRoot/consolidar-cache.ps1"
  if($LASTEXITCODE -ne 0){throw 'Cache privado único não confirmado'}
}
& "$PSScriptRoot/preparar-c-pso.ps1" -Commit '91214d01e44c28785c1552b8acb1eef614b5b4c6'
exit $LASTEXITCODE
