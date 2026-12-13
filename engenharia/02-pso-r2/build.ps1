param([ValidateSet('test','release','all')][string]$Stage='all')
. "$PSScriptRoot/env.ps1"
New-Item -ItemType Directory -Force "$w/logs","$w/temp" | Out-Null
$sha=git rev-parse HEAD
if(git status --porcelain){throw 'dirty'}
(Get-Process -Id $PID).ProcessorAffinity=[intptr]5
foreach($kind in 'test','release'){
 if($Stage -ne 'all' -and $Stage -ne $kind){continue}
 Assert-FreeQueue
 "$(Get-Date -Format o) $kind iniciado $sha" | Add-Content "$w/logs/build-history.txt"
 if($kind -eq 'test'){
  $ErrorActionPreference='Continue'
  & cargo test --release -j1 --offline --locked -p larp-gpu --lib --no-run *> "$w/logs/test.log"
  $rc=$LASTEXITCODE
  $ErrorActionPreference='Stop'
 }else{
  $ErrorActionPreference='Continue'
  & cargo build --release -j1 --offline --locked -p larp --bin vodka *> "$w/logs/release.log"
  $rc=$LASTEXITCODE
  $ErrorActionPreference='Stop'
 }
 if($rc){Get-Content "$w/logs/$kind.log" -Tail 40;throw $kind}
 if((git rev-parse HEAD) -ne $sha -or (git status --porcelain)){throw 'tree changed'}
 "$(Get-Date -Format o) $kind compilado $sha" | Add-Content "$w/logs/build-history.txt"
 Get-Content "$w/logs/$kind.log" -Tail 3
}
