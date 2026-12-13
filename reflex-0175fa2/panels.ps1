. "$PSScriptRoot/check.ps1"
python -B -X utf8 "$work/panels.py"
if($LASTEXITCODE){throw 'render F10'}
if((Get-DrsHashes) -ne $before){throw 'DRS changed'}
