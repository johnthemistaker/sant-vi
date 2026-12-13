$ErrorActionPreference='Stop'
$build=Get-ChildItem -LiteralPath $PSScriptRoot -Filter 'texheap-trim-*.log' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
$warp=Get-ChildItem -LiteralPath $PSScriptRoot -Filter 'texheap-warp-*.log' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (!$build -or !$warp) {throw 'Validação da candidata incompleta'}
$b=Get-Content -LiteralPath $build.FullName -Raw
$w=Get-Content -LiteralPath $warp.FullName -Raw
if($b -notmatch 'trim_pressure_requires_sustained_pressure_and_limits_retry_churn \.\.\. ok' -or
   $b -notmatch 'código 0' -or $w -notmatch 'mip bytes identical' -or $w -notmatch 'código 0'){
    throw 'Build ou teste WARP ainda não passou'
}
& "$PSScriptRoot/preparar-d-vram.ps1" -Commit 'bd0589a9a72d9be51dadf7f1960ca91f06dca52d'
exit $LASTEXITCODE
