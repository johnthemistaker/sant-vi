param([switch]$Rebuild,[switch]$Rejoin,[switch]$SkipTiming)
$ErrorActionPreference='Stop'
$root=$PSScriptRoot
function Invoke-SantPython([string]$file) {
 Set-Location $root
 Assert-FreeQueue
 python -B $file
 if($LASTEXITCODE){throw $file}
}
. "$root/env.ps1"
if((git status --porcelain)){throw 'Commit or isolate edits first'}
$initialHead=git rev-parse HEAD
if($Rejoin){
 & "$root/extract.ps1"
 Invoke-SantPython 'trace.py'
}
foreach($file in 'feed_report.py','population.py','cadence.py','drivers.py','limits.py','mips_model.py'){Invoke-SantPython $file}
if($Rebuild){
 & "$root/build.ps1"
 & "$root/ui.ps1"
}else{
 $runner=Get-ChildItem "$root/target/release/deps/larp_hle-*.exe" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
 if(!$runner){throw 'Use -Rebuild'}
 & $runner.FullName --test-threads=1 settings:: firstperson:: *> "$root/logs/ui.log"
 if($LASTEXITCODE){throw 'UI'}
 & "$root/ui.ps1" -LauncherOnly
}
& "$root/checks.ps1"
if(!$SkipTiming){
 & "$root/prior.ps1"
 & "$root/writers.ps1"
 & "$root/slots.ps1"
 & "$root/bench.ps1"
 & "$root/sensitivity.ps1"
 Invoke-SantPython 'metrics.py'
}
Invoke-SantPython 'verify.py'
if(!$SkipTiming){Invoke-SantPython 'review.py'}
if((git -C "$root/src" rev-parse HEAD) -ne $initialHead){throw 'HEAD changed'}
Get-FileHash "$root/target/release/vodka.exe"



