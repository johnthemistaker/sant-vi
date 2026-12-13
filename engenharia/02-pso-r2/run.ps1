param([switch]$Rebuild,[switch]$SkipBench)
$ErrorActionPreference='Stop'
$root=$PSScriptRoot
. "$root/env.ps1"
$env:PYTHONUTF8='1'
New-Item -ItemType Directory -Force "$root/logs","$root/temp","$root/evidence" | Out-Null
$expected='56af84187a818d7c148da0d73bf6ad839ad669a9'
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
    git -C src log --oneline -n 6
} | Set-Content -Encoding UTF8 "$root/logs/tools.log"
if($Rebuild){ & "$root/build.ps1" -Stage all }
& "$root/checks.ps1"
if(!$SkipBench){
    & "$root/bench_catalog.ps1"
}
Assert-FreeQueue
python -B "$root/scripts/replay_r2.py" *> "$root/logs/replay-r2.log"
if($LASTEXITCODE){throw 'replay_r2'}
python -B "$root/verify.py"
if($LASTEXITCODE){throw 'verify'}
python -B "$root/manifest.py"
if($LASTEXITCODE){throw 'manifest'}
python -B "$root/manifest.py" --check
if($LASTEXITCODE){throw 'manifest check'}
Get-FileHash "$root/bin/56af841/vodka.exe"
