param([string]$Tag='final',[string]$Plan='planned',[string]$Out='proof')
. "$PSScriptRoot\env-a.ps1"
$base=$PSScriptRoot
$src=Get-Content "$base\$Tag-larp-gpu-test.log" -Raw
$gpu=([regex]::Match($src,'Running unittests [^\r\n]*\(([^()]+larp_gpu-[a-f0-9]+\.exe)\)')).Groups[1].Value
if(!(Test-Path $gpu)){throw 'Test executable unavailable'}
$raw=Get-Content "$base\$Plan.json" -Raw
$planFile=$raw.Substring($raw.IndexOf('{'))|ConvertFrom-Json -AsHashtable
$options=$planFile.launchOptions ?? $planFile.options
foreach ($kv in $options.GetEnumerator()){
 if($kv.Key.StartsWith('LARP_')){[Environment]::SetEnvironmentVariable($kv.Key,$kv.Value,'Process')}
}
& $gpu --ignored video_cache_contract --nocapture *> "$base\$Out.log"
$rc=$LASTEXITCODE
Get-Content "$base\$Out.log" -Tail 14
if ($rc -or !(Select-String -Path "$base\$Out.log" -SimpleMatch 'Verified f72e1d67 identity')) {throw 'failed contract'}
