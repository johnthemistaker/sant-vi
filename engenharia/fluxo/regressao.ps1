$ErrorActionPreference='Stop'
$w=$PSScriptRoot
(Get-Process -Id $PID).PriorityClass='Idle'
$env:TEMP=$env:TMP="$w\temp"
Set-Location -LiteralPath $env:TEMP
foreach($k in [Environment]::GetEnvironmentVariables().Keys){if($k -match '^(LARP_|SANT_|CLANCY_|DARNER_)'){[Environment]::SetEnvironmentVariable($k,$null,'Process')}}
$env:LARP_NVPROFILE_READONLY='1'
$t=@(Get-ChildItem "$w\target\release\deps\larp_gpu-*.exe")
if($t.Count -ne 1){throw 'test binary'}
$runner=$t[0].FullName
foreach($mode in 'B','D','F'){
 $env:LARP_SUBMIT_AHEAD=if($mode -eq 'B'){'0'}else{'1'}
 $env:LARP_FLOW=if($mode -eq 'F'){'1'}else{'0'}
 $file="$w/logs/regressao-$mode.log"
 & $runner --test-threads=1 'list::thin::' 'submitahead::tests' 'host::sendprep::tests' 'fence::tests' --skip s3_binding_bench --skip s32_pin_replay *> $file
 if($LASTEXITCODE){Get-Content $file -Tail 15;throw $mode}
 Get-Content $file -Tail 2
 foreach($held in '0','1'){
  $env:LARP_OPT_RELEASE_HELD=$held
  & $runner --ignored --exact queue::progress::s03a_progress --nocapture --test-threads=1 *>> $file
  if($LASTEXITCODE){throw 'queue progress'}
 }
 if(@(Select-String -Path $file -SimpleMatch 'mirror=1 output=2 held=0').Count -ne 2){throw 'fence'}
}
