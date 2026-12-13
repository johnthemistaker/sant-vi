#Requires -Version 7.5
param([string]$Candidate,[ValidateSet('copy','table','acumulado','scratch','unitario','vencedor')][string]$Rotulo='copy',[string]$Control)
$ErrorActionPreference='Stop'
if(Get-Process vodka,larp,leonida,cargo,rustc -ea 0){throw 'Runtime ou compilador em uso'}
$project='S:/Sant-VI-dev/vodka-20261210'
$out=$PSScriptRoot
if(!$Control){$Control=Join-Path $project 'profunda-original'}
else{$Control=(Resolve-Path -LiteralPath $Control).Path}
$env:TEMP=Join-Path $project 'temp'; $env:TMP=$env:TEMP
$rustc='C:/Users/joaop/.cargo/bin/rustc.exe'
$arms=[ordered]@{original=$Control}
if($Candidate){$arms['candidata']=$Candidate}
$flavor=if($Candidate){"ab-$Rotulo"}else{'base'}
$csvCopy=Join-Path $out ("copy-$flavor.csv")
$csvTable=Join-Path $out ("table-$flavor.csv")
'arm,rep,case,n,batches,spans,digest,ns_per_batch' | Set-Content -LiteralPath $csvCopy
'arm,rep,scope,case,n,digest,ns_per_table' | Set-Content -LiteralPath $csvTable
foreach($arm in $arms.GetEnumerator()){
    $sub=Join-Path $out ("bench/$($arm.Key)-$flavor")
    [void][IO.Directory]::CreateDirectory($sub)
    Copy-Item -LiteralPath "$out/bench-copy.rs","$out/bench-table.rs" -Destination $sub
    & python "$out/extrair-copy.py" $arm.Value $sub
    if($LASTEXITCODE){exit $LASTEXITCODE}
    & python "$out/extrair-table.py" $arm.Value $sub
    if($LASTEXITCODE){exit $LASTEXITCODE}
    Push-Location -LiteralPath $arm.Value
    try {
        foreach($name in 'copy','table'){
            & $rustc --edition=2024 -C opt-level=3 -C target-cpu=x86-64-v3 -A dead_code -A private_interfaces "$sub/bench-$name.rs" -o "$sub/$name.exe"
            if($LASTEXITCODE){exit $LASTEXITCODE}
        }
    } finally { Pop-Location }
    $identity=[ordered]@{ commit=(git -C $arm.Value rev-parse HEAD); host_sha=(Get-FileHash "$($arm.Value)/crates/larp-gpu/src/host.rs").Hash;
        table_sha=(Get-FileHash "$($arm.Value)/crates/larp-gpu/src/tablefill.rs").Hash;
        draw_sha=(Get-FileHash "$($arm.Value)/crates/larp-gpu/src/draw.rs").Hash;
        copy_program=(Get-FileHash "$sub/copy.exe").Hash; table_program=(Get-FileHash "$sub/table.exe").Hash }
    $identity | ConvertTo-Json | Set-Content -LiteralPath "$sub/identidade.json"
}
foreach($rep in 1..7){
    $order=if($Candidate -and ($rep%2 -eq 0)){@('candidata','original')}else{@($arms.Keys)}
    foreach($arm in $order){
        $sub=Join-Path $out ("bench/$arm-$flavor")
        & "$sub/copy.exe" $arm $rep | Add-Content -LiteralPath $csvCopy
        if($LASTEXITCODE){exit $LASTEXITCODE}
        & "$sub/table.exe" $arm $rep | Add-Content -LiteralPath $csvTable
        if($LASTEXITCODE){exit $LASTEXITCODE}
    }
}
exit 0

