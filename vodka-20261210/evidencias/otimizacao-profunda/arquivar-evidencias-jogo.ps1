$ErrorActionPreference='Stop'
$root='C:\Sant-VI-dev\vodka-20261210\profunda-capturas'
$to=Join-Path $PSScriptRoot 'jogo'
[void][IO.Directory]::CreateDirectory($to)
$rows=foreach($run in Get-ChildItem -LiteralPath $root -Directory){
    if($run.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Redirecionamento na captura'}
    $dst=Join-Path $to $run.Name
    [void][IO.Directory]::CreateDirectory($dst)
    foreach($f in Get-ChildItem -LiteralPath $run.FullName -File){
        if($f.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Arquivo de captura redirecionado'}
        $p=Join-Path $dst $f.Name
        Copy-Item -LiteralPath $f.FullName -Destination $p
        $before=(Get-FileHash -LiteralPath $f.FullName).Hash
        $after=(Get-FileHash -LiteralPath $p).Hash
        if($before -cne $after){throw "SHA divergente em $p"}
        [pscustomobject]@{run=$run.Name;file=$f.Name;bytes=$f.Length;sha256=$after}
    }
}
$rows | Export-Csv -LiteralPath "$to/sha256.csv" -Encoding utf8
"Arquivados $($rows.Count) arquivos de evidência sem copiar saves."

