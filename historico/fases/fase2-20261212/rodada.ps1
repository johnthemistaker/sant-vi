& "$PSScriptRoot/env.ps1" -Task {
 $ssd='C:/Sant-VI-dev/fase2-20261212'
 $tag=$env:F2_TAG
 $modo=$env:F2_MODO
 $drs=(Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin').Hash -join ','
 foreach($key in [Environment]::GetEnvironmentVariables().Keys){
  if($key -match '^(LARP_|SANT_|CLANCY_|DARNER_)'){[Environment]::SetEnvironmentVariable($key,$null,'Process')}
 }
 $env:LARP_NVPROFILE_READONLY='1'
 git rev-parse HEAD
 rustc -Vv
 if($modo -eq 'Dados'){
  python -X utf8 -B "$lab/resultados.py"
  if($LASTEXITCODE){exit $LASTEXITCODE}
 }elseif($modo -in 'CPU','CPUBase','Final'){
  cargo test --locked --offline --release -p larp-gpu --lib --no-run
  if($LASTEXITCODE){exit $LASTEXITCODE}
  $t="$ssd/$tag.exe"
  Copy-Item -LiteralPath "$lab/target/release/deps/larp_gpu-88b6559415f011d8.exe" -Destination $t
  Get-FileHash $t|Format-List
  $env:TEMP=$env:TMP="$ssd/test-temp"
  if($modo -in 'CPU','CPUBase'){
   $env:LARP_FEED_SWEEP='1'
   $env:LARP_THIN_BATCH='1'
   $env:LARP_RETIRE_OUTSIDE='1'
   $cases=if($modo -eq 'CPUBase'){'heapfeed::conflict::test::measure','list::thin::batch::tests::measure'}else{'shadow::retire_bench::measure_retirement','heapfeed::conflict::test::measure_edges'}
   foreach($case in $cases){
    & $t --test-threads=1 --ignored --exact --nocapture $case
    if($LASTEXITCODE){exit $LASTEXITCODE}
   }
  }else{
   $env:LARP_RT_INDEXED='1'
   $env:LARP_WINDOW_GAP='1'
   $env:LARP_RT_GUARDS='1'
   $env:LARP_TABLE_PAGES='staged'
   $env:LARP_CARD_HEAPS='ends128'
   & $t --test-threads=1
   if($LASTEXITCODE){exit $LASTEXITCODE}
   $env:TEMP=$env:TMP="$lab/temp"
   cargo test --locked --offline --release -p larp-gpu --doc -- --test-threads=1
   if($LASTEXITCODE){exit $LASTEXITCODE}
   cargo test --locked --offline --release -p larp-shader -- --test-threads=1
   if($LASTEXITCODE){exit $LASTEXITCODE}
   $env:VODKA_BUILD_ID="sant-f2-$(git rev-parse HEAD)"
   cargo build --release --locked --offline -p larp --bin vodka
   if($LASTEXITCODE){exit $LASTEXITCODE}
   $out=New-Item -ItemType Directory "$lab/bin/$tag"
   Copy-Item -LiteralPath "$lab/target/release/vodka.exe","$lab/target/release/vodka.d" -Destination $out.FullName
   Copy-Item -LiteralPath "$lab/src/target/shader-replace" -Destination $out.FullName -Recurse
   Get-FileHash "$($out.FullName)/vodka.exe"|Format-List
  }
 }else{
  python -X utf8 -B "$lab/entrega.py" $modo
  if($LASTEXITCODE){exit $LASTEXITCODE}
 }
 if($drs -ne ((Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin').Hash -join ',')){throw 'DRS changed'}
 Write-Output 'DRS unchanged'
 exit 0
}

