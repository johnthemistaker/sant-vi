$ErrorActionPreference='Stop'
. "$PSScriptRoot\env.ps1"
$w=$PSScriptRoot
$log="$w\logs"
$env:SANT_VALIDATE_REPLACEMENTS="$w\src\target\shader-replace"
$env:SANT_READER_DIR=$env:SANT_VALIDATE_REPLACEMENTS
$env:SANT_STOCK_READERS='C:\Sant-VI-dev\Next-build\sem-leitores'
$env:S32_CHUNKS='S:\Sant-VI-dev\fase32-20261212\offline-plan\chunks.txt'
$env:S32_DXIL='S:\Sant-VI-dev\fase32-20261212\gpu-matrix\095d38c\mesh-corpus'
$profile=Get-Content scripts/next/perfil.json -Raw | ConvertFrom-Json -AsHashtable
foreach ($pair in $profile.GetEnumerator()){[Environment]::SetEnvironmentVariable($pair.Key,$pair.Value,'Process')}
function Test-OfflineBinary([string]$crate,[string]$tag,[string[]]$filters){
 $path=(Get-ChildItem "$env:CARGO_TARGET_DIR\release\deps\$crate-*.exe" | Sort-Object LastWriteTime -Descending)[0].FullName
 & $path --test-threads=2 @filters *> "$log\$tag.txt"
 if ($LASTEXITCODE -or !(Select-String -Path "$log\$tag.txt" -Pattern 'test result: ok. [1-9]')){Get-Content "$log\$tag.txt" -Tail 28;throw $tag}
 Get-Content "$log\$tag.txt" -Tail 2
}
Test-OfflineBinary larp_gpu gpu-opt @('--skip','rt::gpu_test::','--skip','wait32_mask_on_guest_queues','--skip','readback_write_ranges_on_hardware','--skip','gpu_matches_cpu_detile','--skip','on_gpu','--skip','real_shader_visible','--skip','requires_device')
Test-OfflineBinary larp_gpu gpu-opt-extra @('--ignored','indexed_package','s32_pin_replay','s32_mesh_host_path')
Test-OfflineBinary larp_shader shader-opt @()
Test-OfflineBinary larp_shader shader-opt-extra @('--ignored','alu_validate_dxil','mesh_wave32_dxil_validator','validate_packaged_replacements','--nocapture')
