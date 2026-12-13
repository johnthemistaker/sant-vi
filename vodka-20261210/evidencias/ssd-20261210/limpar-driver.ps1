#Requires -Version 7.5
$ErrorActionPreference='Stop'
if (Get-Process -Name vodka,larp,leonida,game_scarlett_master,cargo,rustc -ErrorAction SilentlyContinue) { throw 'Runtime ou build em uso' }
$cutoff=[datetime]::new(2026,12,10,0,0,0)
$local='C:\Users\joaop\AppData\Local'
$roots=@("$local\NVIDIA\DXCache","$local\NVIDIA\GLCache","$local\D3DSCache")
function Assert-Physical($path) {
    for($p=[IO.Path]::GetFullPath($path);$p;$p=[IO.Path]::GetDirectoryName($p)) {
        if ((Get-Item -LiteralPath $p -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Junção no caminho: $p" }
    }
}
function Get-FilesPhysical($dir) {
    foreach($entry in Get-ChildItem -LiteralPath $dir -Force) {
        if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Link inesperado: $($entry.FullName)" }
        if($entry.PSIsContainer){ Get-FilesPhysical $entry.FullName } else { $entry }
    }
}
$plan=@(foreach($root in $roots) {
    if (!(Test-Path -LiteralPath $root -PathType Container)) {continue}
    Assert-Physical $root
    foreach($f in Get-FilesPhysical $root) {
        [pscustomobject]@{root=$root;path=$f.FullName;bytes=$f.Length;ticks=$f.LastWriteTimeUtc.Ticks;old=($f.LastWriteTime -lt $cutoff)}
    }
})
$plan | Export-Csv -LiteralPath "$PSScriptRoot/driver-antes.csv" -Encoding utf8 -NoTypeInformation
$result=@(foreach($f in $plan | Where-Object old) {
    $state='apagado'
    if (!$f.path.StartsWith($f.root + '\',[StringComparison]::OrdinalIgnoreCase)) {throw "Fora do escopo: $($f.path)"}
    try {
        $now=Get-Item -LiteralPath $f.path -Force
        if ($now.PSIsContainer -or ($now.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $now.LastWriteTime -ge $cutoff -or $now.LastWriteTimeUtc.Ticks -ne $f.ticks) {$state='preservado-mudou'}
        else {Remove-Item -LiteralPath $f.path -Force}
    } catch { $state = $_.Exception.Message }
    [pscustomobject]@{root=$f.root;path=$f.path;bytes=$f.bytes;state=$state}
})
$result | Export-Csv -LiteralPath "$PSScriptRoot/driver-remocoes.csv" -Encoding utf8 -NoTypeInformation
$new=@(foreach($f in $plan | Where-Object {-not $_.old}) {
    $now=Get-Item -LiteralPath $f.path -Force -ErrorAction SilentlyContinue
    [pscustomobject]@{root=$f.root;path=$f.path;bytes=$f.bytes;intacto=($null -ne $now -and $now.Length -eq $f.bytes -and $now.LastWriteTimeUtc.Ticks -eq $f.ticks)}
})
$new | Export-Csv -LiteralPath "$PSScriptRoot/driver-preservados.csv" -Encoding utf8 -NoTypeInformation
$summary = foreach($root in $roots) {
    $deleted=@($result | Where-Object {$_.root -eq $root -and $_.state -eq 'apagado'})
    $protected=@($new | Where-Object {$_.root -eq $root})
    [pscustomobject]@{root=$root;deleted=$deleted.Count;deletedBytes=($deleted|Measure-Object bytes -Sum).Sum;skipped=@($result|Where-Object {$_.root -eq $root -and $_.state -ne 'apagado'}).Count;protected=$protected.Count;protectedBytes=($protected|Measure-Object bytes -Sum).Sum;changed=@($protected|Where-Object {-not $_.intacto}).Count}
}
$summary | ConvertTo-Json | Set-Content "$PSScriptRoot/driver-resumo.json" -Encoding utf8

