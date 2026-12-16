$ErrorActionPreference='Stop'
$env:VODKA_SHADER_REPLACE_DIR=Join-Path $env:CARGO_TARGET_DIR 'compat'
$env:PSModulePath="$env:SystemRoot\System32\WindowsPowerShell\v1.0\Modules;$env:ProgramFiles\WindowsPowerShell\Modules"
& pwsh -NoProfile -File "$PSScriptRoot\cargo.ps1" -Log 'v072_cache_compat.log' -Cmd 'test --offline --locked -p larp-gpu --test v072_cache_compat' | Select-Object -Last 32
$compat=$LASTEXITCODE
Remove-Item Env:VODKA_SHADER_REPLACE_DIR
& pwsh -NoProfile -File "$PSScriptRoot\cargo.ps1" -Log 'subrender.log' -Cmd 'test --offline --locked -p larp --bin SantVi subrender' | Select-Object -Last 32
if ($LASTEXITCODE -or $compat) {exit 1}
