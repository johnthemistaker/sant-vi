param([switch]$Rebuild)
. "$PSScriptRoot\env.ps1"
if (-not (Get-Process vodka,game_scarlett_master -ErrorAction Ignore)) {
  (Get-Process -Id $PID).PriorityClass='BelowNormal'
  $env:CARGO_BUILD_JOBS='3'
}
if ($Rebuild) {
 cargo test --locked --no-run --lib -p larp-gpu -p larp-hle *> "$v\recheck.log"
 if ($LASTEXITCODE) { Get-Content "$v\recheck.log" -Tail 32;throw 'compile' }
}
$log=if($Rebuild){"$v\recheck.log"}else{"$v\recheck.log"}
foreach($crate in 'gpu','hle'){
 $line=(Get-Content $log|Where-Object {$_ -like "*Executable unittests *larp_$crate-*.exe)*"} |Select-Object -Last 1)
 if(!$line){throw "Missing test binary $crate"}
 $exe=([regex]::Match($line,'\(([^()]+\.exe)\)')).Groups[1].Value
 if(!(Test-Path -LiteralPath $exe)){throw $exe}
 $exe|Set-Content "$v\$crate-exe.txt"
 & $exe --list > "$v\$crate-list.log"
 if($LASTEXITCODE){throw "list $crate"}
}
$env:TEMP=$env:TMP="C:\Sant-VI-dev\Next-build\temp\onda1b"
[void][IO.Directory]::CreateDirectory($env:TEMP)
foreach($crate in 'gpu','hle'){
 $exe=(Get-Content "$v\$crate-exe.txt" -Raw).Trim()
 Set-Location "$r\crates\larp-$crate"
 & $exe --test-threads=1 > "$v\$crate-suite.log" 2>&1
 $code=$LASTEXITCODE
 Get-Content "$v\$crate-suite.log" -Tail 10
 if($code){throw "$crate tests $code"}
}


