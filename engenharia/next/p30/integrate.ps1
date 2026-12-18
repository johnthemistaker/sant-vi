$ErrorActionPreference='Stop'
Set-Location "$PSScriptRoot\a"
if ((Get-Date) -lt [datetime]'2026-12-16T20:12:00') { throw 'early' }
if((git status --porcelain) -or (git branch --show-current) -ne 'sant/p30-a'){throw 'tree not ready'}
git switch -c sant/p30
if($LASTEXITCODE){throw 'switch failed'}
foreach($branch in 'sant/p30-b','sant/p30-c'){
 git merge --no-ff --no-edit $branch
 if($LASTEXITCODE){throw "merge $branch"}
}
python -X utf8 ..\manifest.py
if($LASTEXITCODE){throw 'manifest'}
git diff --check
if($LASTEXITCODE){throw 'diff'}
git diff -- crates/larp-gpu/src/pipeline/manifest.rs
git status --short
