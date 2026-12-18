$ErrorActionPreference='Stop'
. "$PSScriptRoot\env-a.ps1"
$env:RUST_TEST_THREADS='1'
$base=$PSScriptRoot
$head=git rev-parse HEAD
if((git status --porcelain) -or (git branch --show-current) -ne 'sant/p30'){throw 'not clean or wrong branch'}
"$head $(Get-Date -Format o)"|Set-Content "$base\suite-state.txt"
foreach($pkg in 'larp-gpu','larp-hle','larp-loader','larp-game'){
 $log="$base\final-$pkg-test.log"
 cargo test --locked --offline -j 4 -p $pkg *> $log
 $rc=$LASTEXITCODE
 "$pkg exit=$rc $(Get-Date -Format o)"|Add-Content "$base\suite-state.txt"
 if($rc){throw "$pkg failed"}
 if($pkg -eq 'larp-gpu'){
  pwsh -NoProfile -File "$base\proof.ps1" *> "$base\proof-result.txt"
  $rc=$LASTEXITCODE
  "proof exit=$rc $(Get-Date -Format o)"|Add-Content "$base\suite-state.txt"
 }
}
if((git rev-parse HEAD) -ne $head){throw 'changed'}
