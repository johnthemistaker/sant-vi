. "$PSScriptRoot/env.ps1"
Set-Location $w
foreach($id in 's3-diag','s3-rua'){
 Assert-FreeQueue
 $prefix="Sant-VI-dev\fase3-20261212\sessoes\$id\logs"
 & 'C:/Program Files/7-Zip/7z.exe' e -mmt1 -aos "-o$w/temp/$id" "$w/../../backups-C-20261212-1328/dev.7z" "$prefix\timeline.tsv" "$prefix\events.log" "$prefix\play.err" *> "logs/extract-$id.log"
 if($LASTEXITCODE -or !(Test-Path "temp/$id/timeline.tsv")){throw $id}
}
