$ErrorActionPreference='Stop'
& "$PSScriptRoot/empacotar-ab.ps1" -Braco profunda-ref -Exe 'S:/Sant-VI-dev/vodka-20261210/target-profunda-medicao/release/vodka.exe' -Commit 5d1357bbe3873c4c08b56d0541db6cd237c9490d
if($LASTEXITCODE){exit $LASTEXITCODE}
& "$PSScriptRoot/baseline-jogo.ps1" -Executar -Modelo70 -Braco A-original -Tag r11-stock
exit 0
