$ErrorActionPreference='Stop'
if(Get-Process vodka,larp,game_scarlett_master,vereda -ErrorAction Ignore){throw 'busy'}
python -B -X utf8 finish.py
if($LASTEXITCODE){throw 'final inventory'}
