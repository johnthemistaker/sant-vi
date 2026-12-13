. "$PSScriptRoot/env.ps1"
$runner=(Get-ChildItem "$w/target/release/deps/larp_gpu-*.exe" | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
Set-Location $w
& $runner --test-threads=1 --ignored --nocapture s3_binding_bench s3_watch_bench *> logs/prior.log
if($LASTEXITCODE){throw 'prior'}
$env:SANT_S3_COPY_SIZES="$w/temp/sizes.txt"
python -B -c "import csv,pathlib;pathlib.Path('temp/sizes.txt').write_text(''.join(r['n']+'\n' for r in csv.DictReader(open('../../fase3-20261212/evidence/s3-rua-work.csv')) if r['event']=='copy_send'))"
if($LASTEXITCODE){throw 'sizes'}
foreach($j in 0..10){
 foreach($v in @(($j%2),(1-($j%2)))){
  Assert-FreeQueue
  $env:LARP_S3_COPY_ORDER="$v"
  & $runner --test-threads=1 --ignored --nocapture s3_copy_trace *> "logs/copy-$j-$v.log"
  if($LASTEXITCODE){throw "copy $j $v"}
 }
}
Copy-Item logs/checks-pins.log logs/timing-pins.log -Force
python -B prior.py
if($LASTEXITCODE){throw 'metrics prior'}

