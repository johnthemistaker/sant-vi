$ErrorActionPreference='Stop'
& "$PSScriptRoot/executar-bench.ps1"
if($LASTEXITCODE){exit $LASTEXITCODE}
& "$PSScriptRoot/gpu-base.ps1"
exit $LASTEXITCODE
