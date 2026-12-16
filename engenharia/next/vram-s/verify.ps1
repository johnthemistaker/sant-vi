param([string]$Plan)
. "$PSScriptRoot\env.ps1"
$exe=Join-Path $env:CARGO_TARGET_DIR 'debug\deps\larp_gpu-cdd0dc274a543693.exe'
if (!$Plan) {
    & $exe --list | Set-Content "$v\list.log"
    & $exe --test-threads=2 'heaps::' 'sparse::' 'mips::' 'pieces::' 'cardmem::' 'texheap::' 'pipeline::manifest::' 'framewarp::' 'xefg::' 'rr::' 'dlss::' 'texevents::' 'hostmem::' 'streamline::' --skip 'failed_growth_of_the_shims' *> "$v\tests.log"
    Get-Content "$v\tests.log" -Tail 9
    if($LASTEXITCODE){throw 'tests'}
    $Plan="$v\before.json"
}
$raw=Get-Content $Plan -Raw;$a=($raw.Substring($raw.IndexOf("{"))|ConvertFrom-Json -AsHashtable).options
foreach($kv in $a.GetEnumerator()){if($kv.Key -like 'LARP_*'){[Environment]::SetEnvironmentVariable($kv.Key,$kv.Value,'Process')}}
$env:LARP_TEX_BLOCK_MB='32'
$env:LARP_COMPACT_TEXTURES='pressure'
& $exe --ignored video_cache_contract --nocapture *> "$v\proof.log"
Get-Content "$v\proof.log" -Tail 15
if($LASTEXITCODE){throw 'proof'}
