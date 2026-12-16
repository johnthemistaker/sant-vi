. "$PSScriptRoot\env.ps1"
$plan=Get-Content "$PSScriptRoot\..\logs\dry-run.json" -Raw |ConvertFrom-Json -AsHashtable
$opt=Get-Content 'C:\Sant-VI-dev\Sant-VI-Next\logs\20261213-233840-048209\config.json' -Raw|ConvertFrom-Json -AsHashtable
foreach($v in $opt.options.GetEnumerator()){if($v.Key -like 'LARP_*'){[Environment]::SetEnvironmentVariable($v.Key,$v.Value,'Process')}}
$env:LARP_DATA_DIR='C:\Users\joaop\Projetos\Sant-VI\forks\sant-vi-next\data'
$env:LARP_XESS_PATH='C:\Sant-VI-dev\Sant-VI-Next\bin\xess'
$env:LARP_FRAME_GENERATOR='dlss'
$env:LARP_RR='on'
$env:LARP_REFLEX='boost'
$env:LARP_FRAME_GENERATION='2x'
$exe=Get-ChildItem "$env:CARGO_TARGET_DIR\debug\deps\larp_gpu-*.exe" |Sort-Object LastWriteTime -Descending|Select-Object -First 1
& $exe.FullName --ignored video_cache_contract --nocapture
exit $LASTEXITCODE
