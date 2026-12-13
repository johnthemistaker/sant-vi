$d=(Resolve-Path "$PSScriptRoot/../03a-submissao").Path
. "$d/env.ps1"
$w=$PSScriptRoot
$env:TMP=$env:TEMP="$w/temp"
Set-Location $w
foreach($Before in $true,$false){
 $p=((Get-Content "$d/progress.ps1"|Select-Object -Skip 2) -join [Environment]::NewLine).Replace('$w/target','$d/target')
 Invoke-Expression $p
}
& "$d/target/production-tests.exe" --ignored --exact host::s03a_late_owner --test-threads=1
if($LASTEXITCODE){throw 'late'}
& "$d/target/ring.exe"
if($LASTEXITCODE){throw 'ring'}
$c=(Get-Content "$d/checks.ps1"|Where-Object {$_ -notmatch 'Remove-Item -Force'}) -join [Environment]::NewLine
Invoke-Expression ($c.Replace('. "$PSScriptRoot/env.ps1"','').Replace('$w/target','$d/target'))
