param([switch]$Rebuild,[switch]$Rejoin,[switch]$SkipTiming,[switch]$ReuseUI)
$ErrorActionPreference='Stop'
$root=$PSScriptRoot
. "$root/env.ps1"
$env:PYTHONUTF8='1'
function Invoke-CpuScript([string]$name){
 Assert-FreeQueue
 Set-Location $root
 python -B $name
 if($LASTEXITCODE){throw $name}
}
if((git rev-parse HEAD) -ne 'ed6e32966383067ad6b8753065082a1a40dc76cf' -or (git status --porcelain)){throw 'base checkout'}
Set-Location $root
& {Get-Date -Format o;git --version;cargo -V;rustc -Vv;python -B -V;Get-PSDrive C,S|Format-Table Name,Free;git -C src worktree list} *> logs/tools.log
if($Rebuild){ & "$root/build.ps1" }
if(!$ReuseUI){
 if($Rebuild){ & "$root/ui.ps1" }
 else{
  $runner=Get-ChildItem "$root/target/release/deps/larp_hle-*.exe"
  if(@($runner).Count -ne 1){throw 'Run -Rebuild first'}
  & $runner.FullName --test-threads=1 settings:: firstperson:: *> "$root/logs/ui.log"
  if($LASTEXITCODE){throw 'UI'}
  & "$root/ui.ps1" -LauncherOnly
 }
}
& "$root/checks.ps1"
& "$root/lab.ps1"
. "$root/env.ps1"
Set-Location $root
$env:CARGO_TARGET_DIR="$root/lab-target"
$env:CARGO_PROFILE_DEV_DEBUG='0'
cargo build --offline -j1 --manifest-path probe-test/Cargo.toml *> logs/probe-build.log
if($LASTEXITCODE){Get-Content logs/probe-build.log -Tail 25;throw 'probe build'}
$env:LARP_S01_FEED='1'
& "$root/lab-target/debug/offline-feed-test.exe" *> logs/probe.log
if($LASTEXITCODE){throw 'probe'}
Invoke-CpuScript 'feed_report.py'
Invoke-CpuScript 'probe.py'
Invoke-CpuScript 'blocking.py'
if($Rejoin){Invoke-CpuScript 'producer.py';Invoke-CpuScript 'competition.py';Invoke-CpuScript 'chart.py'}
& "$root/bench.ps1" -FlagsOnly:$SkipTiming
if(!$SkipTiming){
 & "$root/stride.ps1"
 Invoke-CpuScript 'review.py'
}
Invoke-CpuScript 'verify.py'
Get-FileHash "$root/bin/ed6e329/vodka.exe"

