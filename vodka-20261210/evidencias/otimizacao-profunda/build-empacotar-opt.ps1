$ErrorActionPreference='Stop'
& "$PSScriptRoot/build-medicao.ps1"
if($LASTEXITCODE){exit $LASTEXITCODE}
$commit=Get-Content "$PSScriptRoot/commit-profunda-opt.txt"
& "$PSScriptRoot/empacotar-ab.ps1" -Braco profunda-opt -Exe 'S:/Sant-VI-dev/vodka-20261210/target-profunda-opt/release/vodka.exe' -Commit $commit
exit $LASTEXITCODE
