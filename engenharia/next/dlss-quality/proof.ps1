param([string]$Plan='planned',[string]$Out='proof-before')
. "$PSScriptRoot\env.ps1"
$src=Get-Content "$w\logs\suite.log" -Raw
$gpu=([regex]::Match($src,'Running unittests [^\r\n]*\(([^()]+larp_gpu-[a-f0-9]+\.exe)\)')).Groups[1].Value
if(!(Test-Path $gpu)){throw 'larp-gpu test binary missing'}
$planFile=Get-Content "$w\logs\$Plan.json" -Raw |ConvertFrom-Json -AsHashtable
$options=$planFile.launchOptions ?? $planFile.options
foreach ($kv in $options.GetEnumerator()){
 if($kv.Key.StartsWith('LARP_')){[Environment]::SetEnvironmentVariable($kv.Key,$kv.Value,'Process')}
}
& $gpu --ignored video_cache_contract --nocapture *> "$w\logs\$Out.log"
$rc=$LASTEXITCODE
Get-Content "$w\logs\$Out.log" -Tail 10
if ($rc -or !(Select-String -Path "$w\logs\$Out.log" -SimpleMatch 'Matched 94566 entries')) {throw 'cache reader'}
