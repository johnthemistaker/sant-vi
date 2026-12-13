param([ValidateSet('plain','probe','release','all')][string]$Stage='all')
. "$PSScriptRoot/env.ps1"
if(git status --porcelain){throw 'dirty'}
$sha=git rev-parse HEAD
function Invoke-BuildStage([string]$name,[string[]]$argv) {
    Assert-FreeQueue
    $file="$w/logs/$name.log"
    "$(Get-Date -Format o) $name $sha" | Add-Content "$w/logs/build-history.txt"
    $ErrorActionPreference='Continue'
    & cargo @argv -j1 --offline --locked *> $file
    $rc=$LASTEXITCODE
    $ErrorActionPreference='Stop'
    if($rc){Get-Content $file -Tail 60;throw $name}
    if((git rev-parse HEAD) -ne $sha -or (git status --porcelain)){throw 'tree changed'}
    Get-Content $file -Tail 4
}
if($Stage -in 'plain','all'){
    Invoke-BuildStage 'candidate-test' @('test','--no-run','--release','-p','larp-gpu','--lib')
    $runner="$w/target/release/deps/"+[regex]::Match((Get-Content "$w/logs/candidate-test.log" -Raw),'larp_gpu-[a-f0-9]+\.exe').Value
    Copy-Item $runner "$w/target/production-tests.exe" -Force
    & "$w/progress.ps1"
    & $runner --ignored --exact host::s03a_late_owner --test-threads=1 *> "$w/logs/late.log"
    if($LASTEXITCODE -or !(Select-String -Path "$w/logs/late.log" -SimpleMatch '1 passed')){throw 'ownership'}
    & "$w/checks.ps1"
    Set-Location $w
    python -B replay.py *> logs/replay.log
    if($LASTEXITCODE){throw 'replay'}
    Set-Location "$w/src"
}
if($Stage -in 'release','all'){
    Invoke-BuildStage 'release' @('build','--release','-p','larp','--bin','vodka')
}
if($Stage -in 'probe','all'){
    $env:VODKA_BUILD_ID="sant-03a-probe-$sha"
    Invoke-BuildStage 'probe-check' @('check','--release','-p','larp','--bin','vodka','--features','s03a')
    Invoke-BuildStage 'probe-test' @('test','--release','--no-run','-p','larp-gpu','--lib','--features','s03a')
    $runner="$w/target/release/deps/"+[regex]::Match((Get-Content "$w/logs/probe-test.log" -Raw),'larp_gpu-[a-f0-9]+\.exe').Value
    Copy-Item $runner "$w/target/probe-tests.exe" -Force
}
