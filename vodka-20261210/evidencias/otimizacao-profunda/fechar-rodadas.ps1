$ErrorActionPreference='Stop'
if(Get-Process vodka,larp,cargo,rustc -ea 0){throw 'Host ocupado'}
& "$PSScriptRoot/arquivar-evidencias-jogo.ps1"
python "$PSScriptRoot/resumir-r11-ab.py" "$PSScriptRoot/jogo" $PSScriptRoot
exit $LASTEXITCODE
