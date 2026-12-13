# Only the Rust test harness is started here. No game, config, saves, or input.
$ErrorActionPreference='Stop'
$base='C:\Sant-VI-dev\reflex-32\Jogar\bin'
$runner=Join-Path $base 'reflex-offline-qa.exe'
if((Get-Item -LiteralPath $base).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'reparse path'}
if(Test-Path -LiteralPath $runner){throw 'occupied test path'}
$expected=(Get-FileHash -LiteralPath "$bin/runner.exe").Hash
$library=Join-Path $base 'latewarp\nvngx_latewarp.dll'
Confirm-ReflexFile $library
$env:LARP_DLSS_PATH=Join-Path $base 'dlss'
$env:LARP_STREAMLINE_DIR=Join-Path $base 'streamline'
$env:LARP_FRAME_WARP='1'
$env:LARP_XESS_FG='0'
$env:LARP_FRAME_GENERATION='off'
$env:LARP_RR='off'
$env:LARP_DLSS_PRESET='K'
$env:LARP_UPSCALER='dlss'
$env:LARP_REFLEX='boost'
$log="$work/logs/gpu-local-$rev"
[IO.File]::Copy("$bin/runner.exe",$runner,$false)
try {
 if((Get-FileHash -LiteralPath $runner).Hash -ne $expected){throw 'test file'}
 $child=Start-Process -FilePath $runner -WorkingDirectory $base -ArgumentList '--test-threads=1 --ignored --nocapture --exact framewarp::smoke::hardware' -WindowStyle Hidden -PassThru -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err"
 if(!$child.WaitForExit(90000)){$child.Kill($true);$child.WaitForExit();throw 'GPU timeout'}
 $child.WaitForExit()
 $output=Get-Content "$log.out"
 $output
 if($child.ExitCode -or !($output -match '1 passed; 0 failed') -or @($output -match '^ROT 1920x1080 ').Count -ne 2 -or @($output -eq "MODULE $library").Count -ne 5){Get-Content "$log.err" -Tail 12;throw 'local NGX smoke'}
 Confirm-ReflexFile $library
}finally{
 if([IO.Path]::GetFullPath($runner) -ceq 'C:\Sant-VI-dev\reflex-32\Jogar\bin\reflex-offline-qa.exe' -and (Get-FileHash -LiteralPath $runner).Hash -eq $expected){
  Remove-Item -LiteralPath $runner
 }
 if((Get-DrsHashes) -ne $before){throw 'DRS changed'}
}
