& "$PSScriptRoot/env.ps1" -Task {
    $tag=$env:SANT_TAG
    $env:SANT_CONTROL='sant-a'
    $env:SANT_EXPERIMENT='sant-f'
    $p='C:/ProgramData/NVIDIA Corporation/Drs'
    $before=(Get-FileHash "$p/nvdrsdb*.bin").Hash -join ','
    $nv=python -B "$lab/inspect_profiles.py"
    if($LASTEXITCODE -or ($nv|Where-Object {$_ -match 'sant-[af].exe -166$'}).Count -ne 2){throw "benchmark profile mismatch"}
    switch($env:SANT_MODE){
        'AB' {
            python -B "$lab/compare.py" $tag main
            if($LASTEXITCODE){exit $LASTEXITCODE}
            python -B "$lab/stats.py" $tag
            if($LASTEXITCODE){exit $LASTEXITCODE}
            $env:SANT_CONTROL='sant-f'
            $env:SANT_DATA=$tag
            python -B "$lab/compare.py" "$tag-reads" reads
            if($LASTEXITCODE){exit $LASTEXITCODE}
            python -B "$lab/stats.py" "$tag-reads"
        }
        'Tails' {
            $env:SANT_TAIL_OFFSET=7600000
            python -B "$lab/tails.py" $tag
            if($LASTEXITCODE){exit $LASTEXITCODE}
            python -B "$lab/stats.py" $tag
        }
        'Checks' {
            $env:TEMP=$env:TMP='C:/Sant-VI-dev/pso-20261211/test-temp'
            & 'C:/Sant-VI-dev/pso-20261211/sant-qa.exe' --test-threads=1
            if($LASTEXITCODE){exit $LASTEXITCODE}
            python -B "$lab/compare.py" $tag stress
            if($LASTEXITCODE){exit $LASTEXITCODE}
            python -B "$lab/testlist.py" "$tag-seed"
        }
        'Catalog' {
            $env:SANT_FIXTURE="$lab/evidence/$tag"
            New-Item -ItemType Directory $env:SANT_FIXTURE | Out-Null
            Copy-Item -LiteralPath "$lab/metadata/created-pipelines.bin" -Destination $env:SANT_FIXTURE
            foreach($file in 'capture-drawn','capture-dispatched','later-drawn','later-dispatched'){
                Copy-Item -LiteralPath "$lab/metadata/$file.txt" -Destination $env:SANT_FIXTURE
            }
            $env:SANT_FORMAT_MASK='7'
            $env:SANT_STATES='0'
            & 'C:/Sant-VI-dev/pso-20261211/sant-a.exe' --ignored --exact pipeline::replay::catalog --nocapture
            if($LASTEXITCODE){exit $LASTEXITCODE}
            foreach($file in 'catalog.tsv','later-seed.txt','capture-seed.txt'){
                if((Get-FileHash "$lab/metadata/$file").Hash -ne (Get-FileHash "$env:SANT_FIXTURE/$file").Hash){throw 'catalog mismatch'}
            }
        }
        'Build' {
            cargo build --release --locked --offline -p larp --bin vodka
            if($LASTEXITCODE){exit $LASTEXITCODE}
            $out=New-Item -ItemType Directory "$lab/bin/$tag"
            Copy-Item -LiteralPath "$lab/target/release/vodka.exe" -Destination $out.FullName
            Get-FileHash "$($out.FullName)/vodka.exe"
        }
        default {throw 'unknown mode'}
    }
    if($LASTEXITCODE){exit $LASTEXITCODE}
    if($before -ne ((Get-FileHash "$p/nvdrsdb*.bin").Hash -join ',')){throw 'DRS changed during the experiment'}
    exit 0
}
exit $LASTEXITCODE
