param([string]$tag,[string]$packages,[string]$features='')
. "$PSScriptRoot\env-a.ps1"
$env:RUST_TEST_THREADS='1'
foreach($pkg in $packages.Split(',')){
 foreach($action in 'check','test'){
  $log="..\$tag-$pkg-$action.log"
  $opts=@()
  if($features){$opts+=@('--features',$features)}
  cargo $action --locked --offline -j 4 -p $pkg @opts *> $log
  if($LASTEXITCODE){exit $LASTEXITCODE}
 }
}
