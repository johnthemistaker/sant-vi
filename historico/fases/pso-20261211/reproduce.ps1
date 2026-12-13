[CmdletBinding()]
param(
    [ValidateSet('Audit','AB','Checks','Build','Catalog','Tails')][string]$Mode='Audit',
    [ValidateRange(0,1000000000)][int]$SeedOffset=16000000
)
$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
$ssd='C:/Sant-VI-dev/pso-20261211'
$queue='C:/ReC-relatorios/_work/sant-vi-ng-c1-20261205/fila-pesada.ps1'
$src=Join-Path $lab 'src'
$ref=Join-Path $lab 'control-src'
$rev='8edf6cd3ff1791dbccec1f91b7935e17ca3a5d57'
$ctrl='383f3ec8dc702e64eee9cb754d69234a2a6e78fd'
$base='9ce1d887eb00ee79cb7f100540f69634b7e74a04'
function Test-PsoRevision([string]$Path,[string]$Wanted){
    if ((git -C $Path rev-parse HEAD) -ne $Wanted -or $LASTEXITCODE) {throw "Wrong commit in $Path"}
    if (git -C $Path status --porcelain) {throw "Changes in $Path"}
}
Test-PsoRevision $src $rev
Test-PsoRevision $ref $ctrl
if((Get-FileHash "$ssd/sant-a.exe").Hash -ne '6E1D610D8D6F58858088846423B3E7D05F76703E74ABB7D77BB3010DE31C841B'){throw 'Unexpected control test executable'}
if((Get-FileHash "$ssd/sant-f.exe").Hash -ne '99B108CED430EF0E83E5DF9613C6D1C4956287F195AA47739E614526C2FD9FE1'){throw 'Unexpected candidate test executable'}
if((Get-FileHash "$lab/metadata/later-seed.txt").Hash -ne 'AA8C21FD4FF23A98F979F7C74413BC1AEE86709988B8C0EFA1881A5A5FEE3701'){throw 'Unexpected metadata'}
if((Get-FileHash "$lab/metadata/priority-seed.txt").Hash -ne '4C1B85D603E7AF8800093F00D6DE116C8D50D938863EA3995C587C857D45992A'){throw 'Unexpected priority list'}
if((Get-FileHash "$ssd/sant-qa.exe").Hash -ne '81AA0F8920CE36A18B7347C87C9754FE726777101F32E5FDC3601F3486EB50C8'){throw 'Unexpected QA executable'}
git -C $src diff --check $base HEAD
if($LASTEXITCODE){throw 'git diff --check'}
git -C $src apply --reverse --check "$lab/sant-vi.patch"
if($LASTEXITCODE){throw 'delta did not match'}
if ($Mode -eq 'Audit') {
    python -B "$lab/verify.py"
    if($LASTEXITCODE){throw 'audit failed'}
    return
}
if((Get-PSDrive C).Free -lt 3GB -or (Get-PSDrive S).Free -lt 12GB){throw 'Insufficient space'}
if(Get-Process -Name vodka,larp,clancy,vereda -ErrorAction SilentlyContinue){throw 'Title or launcher busy'}
$env:SANT_TAG='rerun-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff')
$env:SANT_OFFSET=[string]$SeedOffset
$env:SANT_LAB=$lab
$env:SANT_MODE=$Mode
Write-Output $env:SANT_TAG
& $queue -Frente I -Nome "offline-$Mode" -Dir $src -Comando '& "$env:SANT_LAB/offline.ps1"' -Saida "$lab/logs" -TargetDir "$lab/target"
exit $LASTEXITCODE
