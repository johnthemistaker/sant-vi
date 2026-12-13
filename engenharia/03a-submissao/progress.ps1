param([switch]$Before)
. "$PSScriptRoot/env.ps1"
$runner=if($Before){"$w/target/red-tests.exe"}else{"$w/target/production-tests.exe"}
if(!(Test-Path -LiteralPath $runner)){throw 'runner'}
$tag=if($Before){'red'}else{'green'}
foreach($ahead in '0','1'){
 foreach($flag in '0','1'){
    Assert-FreeQueue
    $env:LARP_SUBMIT_AHEAD=$ahead
    $env:LARP_OPT_RELEASE_HELD=$flag
    $out="$w/logs/$tag-$ahead-$flag.log"
    $ErrorActionPreference='Continue'
    & $runner --ignored --exact queue::progress::s03a_progress --nocapture --test-threads=1 *> $out
    $rc=$LASTEXITCODE
    $ErrorActionPreference='Stop'
    Get-Content $out -Tail 19
    if($Before){
        if($rc -ne 101 -or !(Select-String -Path $out -SimpleMatch "mirror=0 output=0 held=5")){throw 'unexpected failure'}
    }elseif($rc -or !(Select-String -Path $out -SimpleMatch 'mirror=1 output=2 held=0')){throw 'regression'}
 }
}
