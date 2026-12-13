param([string]$Tag,[string]$Batch)
$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
$t="C:/Sant-VI-dev/fase25-20261212/$Tag.exe"
if ($Tag -notmatch '^[a-z]+[0-9]+$' -or $Batch -notmatch '^[a-z]+[0-9]+$' -or !(Test-Path $t)){throw 'Invalid runner'}
git rev-parse HEAD
Get-FileHash $t | Format-List
python -X utf8 -B "$lab/pressure.py" $t "late$Batch"
if($LASTEXITCODE){exit $LASTEXITCODE}
python -X utf8 -B "$lab/rotation.py" $t "turn$Batch"
if($LASTEXITCODE){exit $LASTEXITCODE}
python -X utf8 -B "$lab/hintbench.py" $t "bind$Batch" 6 96813202
if($LASTEXITCODE){exit $LASTEXITCODE}
python -X utf8 -B "$lab/psoreplay.py" $t "full$Batch" 6 71198232
if($LASTEXITCODE){exit $LASTEXITCODE}
