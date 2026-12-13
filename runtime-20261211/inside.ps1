& "$PSScriptRoot/env.ps1" -Task {
 $dev=$env:SANT_PRIVATE
 $tag=$env:SANT_TAG
 $mode=$env:SANT_MODE
 $drs=(Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin').Hash -join ','
 $env:SANT_STOCK_READERS='C:/Sant-VI-dev/pso-20261211/candidata/bin/shader-replace'
 $env:SANT_READER_DIR="$dev/candidata/bin/shader-replace"
 git rev-parse HEAD
 rustc -Vv
 if($mode -eq 'Build'){
  cargo build --release --locked --offline -p larp --bin vodka
  if($LASTEXITCODE){exit $LASTEXITCODE}
  $out=New-Item -ItemType Directory "$lab/bin/$tag"
  Copy-Item -LiteralPath "$lab/target/release/vodka.exe","$lab/target/release/vodka.d" -Destination $out.FullName
  Copy-Item -LiteralPath "$lab/src/target/shader-replace" -Destination $out.FullName -Recurse
  Get-FileHash "$($out.FullName)/vodka.exe"|Format-List
  cargo test --release --locked --offline -p larp-shader --lib -- --test-threads=1
  if($LASTEXITCODE){exit $LASTEXITCODE}
 }elseif($mode -eq 'Package'){
  & "$lab/package.ps1"
 }else{
  if($mode -eq 'Checks'){
   cargo test --locked --offline --release -p larp-gpu --lib --no-run
   if($LASTEXITCODE){exit $LASTEXITCODE}
   $exe="$dev/$tag.exe"
   Copy-Item -LiteralPath "$lab/target/release/deps/larp_gpu-88b6559415f011d8.exe" -Destination $exe
  }else{
   $exe="$dev/runtime-qa1.exe"
   if((Get-FileHash $exe).Hash -ne (Get-Content "$lab/evidence/test.sha256" -Raw).Trim()){throw 'QA hash changed'}
  }
  Get-FileHash $exe|Format-List
  $env:TEMP=$env:TMP="$dev/test-temp"
  $env:LARP_CARD_HEAPS='ends128'
  $env:LARP_TABLE_PAGES='staged'
  $env:LARP_RT_INDEXED='1'
  if($mode -eq 'Checks'){
   & $exe --test-threads=1
   if($LASTEXITCODE){exit $LASTEXITCODE}
   & $exe --test-threads=1 --ignored --exact shader_replace::indexed_package
   if($LASTEXITCODE){exit $LASTEXITCODE}
  }elseif($mode -eq 'Pairs'){
   python -X utf8 -B "$lab/paired.py" $exe $tag
   if($LASTEXITCODE){exit $LASTEXITCODE}
  }elseif($mode -eq 'Heaps'){
   & "$lab/heap-matrix.ps1" -Bin $exe -Rounds 8
  }else{
   foreach($case in 'rt::gpu_test::residency::d3d_residency','rt::gpu_test::d3d_positions','shader_replace::indexed_package'){
    & $exe --test-threads=1 --ignored --exact --nocapture $case
    if($LASTEXITCODE){exit $LASTEXITCODE}
   }
   foreach($m in 'mixed128','ends128','ends64'){
    $env:LARP_CARD_HEAPS=$m
    foreach($i in 0,1,2){
     $env:SANT_INTERLEAVE=if($i){'1'}else{$null}
     $env:SANT_FORCE_UPLOAD=if($i -eq 2){'1'}else{$null}
     & $exe --test-threads=1 --nocapture --ignored --exact rt::gpu_test::composed::d3d_composed
     if($LASTEXITCODE){exit $LASTEXITCODE}
    }
   }
  }
 }
 if($drs -ne ((Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin').Hash -join ',')){throw 'DRS changed'}
 Write-Output 'DRS unchanged'
 exit 0
}
exit $LASTEXITCODE

