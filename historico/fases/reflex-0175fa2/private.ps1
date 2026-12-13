 . "$PSScriptRoot/check.ps1"
Set-Location $work
python -B -X utf8 private.py
if($LASTEXITCODE){throw 'seed'}
