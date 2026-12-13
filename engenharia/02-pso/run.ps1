param([switch]$Rebuild,[switch]$SkipBench)
$ErrorActionPreference='Stop'
$root=$PSScriptRoot
. "$root/env.ps1"
$env:PYTHONUTF8='1'
New-Item -ItemType Directory -Force "$root/logs","$root/temp","$root/evidence" | Out-Null
$expected='61a3278f05c58593989ca51dc06f119d8e2204ea'
if((git rev-parse HEAD) -ne $expected -or (git status --porcelain)){throw 'base checkout mismatch'}
Set-Location $root
& {
    Get-Date -Format o
    git --version
    cargo -V
    rustc -Vv
    python -B -V
    Get-PSDrive C,S | Format-Table Name,Free
    git -C src worktree list
} *> "$root/logs/tools.log"
if($Rebuild){ & "$root/build.ps1" -Stage all }
& "$root/checks.ps1"
if(!$SkipBench){
    & "$root/bench_catalog.ps1"
}
Assert-FreeQueue
python -B "$root/scripts/eval_preworld_chain.py" *> "$root/logs/replay-preworld.log"
if($LASTEXITCODE){throw 'eval_preworld_chain'}
python -B "$root/scripts/sensitivity.py" *> "$root/logs/replay-sensitivity.log"
if($LASTEXITCODE){throw 'sensitivity'}
python -B "$root/verify.py"
if($LASTEXITCODE){throw 'verify'}
python -B "$root/manifest.py"
if($LASTEXITCODE){throw 'manifest'}
python -B "$root/manifest.py" --check
if($LASTEXITCODE){throw 'manifest check'}
Get-FileHash "$root/bin/61a3278/vodka.exe"
