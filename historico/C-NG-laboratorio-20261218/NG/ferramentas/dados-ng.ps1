$script:NgRoot = 'C:\Users\joaop\Projetos\Sant-VI\NG'
$script:CnfRoot = 'C:\Users\joaop\Projetos\CNF-referencia'
$script:Original = Join-Path (Split-Path -Parent $script:NgRoot) 'mandy-data\data'
$script:NvidiaDrs = Join-Path $env:ProgramData 'NVIDIA Corporation\Drs'

function Get-NgTree([string]$Root) {
    $rootItem = Get-Item -LiteralPath $Root
    if (-not $rootItem.PSIsContainer -or $rootItem.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) {
        throw "Diretório normal necessário: $Root"
    }
    Get-ChildItem -LiteralPath $Root -Force -Recurse | Sort-Object FullName | ForEach-Object {
        if ($_.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) { throw "Reparse point em $($_.FullName)" }
        if (-not $_.PSIsContainer) {
            '{0} *{1}' -f (Get-FileHash -LiteralPath $_.FullName).Hash, [IO.Path]::GetRelativePath($Root, $_.FullName)
        }
    }
}

function Initialize-NgSaveBase {
    $source = Join-Path $script:CnfRoot 'save-base\data'
    $base = Join-Path $script:NgRoot 'dados\saves-base'
    if (-not (Test-Path -LiteralPath $base)) {
        $stage = (New-Item -ItemType Directory -Path "$base-stage-$([guid]::NewGuid().ToString('n'))").FullName
        $before = @(Get-NgTree $source)
        if (-not $before.Count) { throw "Fonte de saves vazia: $source" }
        Copy-Item -LiteralPath $source -Destination (Join-Path $stage 'data') -Recurse
        $copy = @(Get-NgTree (Join-Path $stage 'data'))
        $after = @(Get-NgTree $source)
        if (($before -join '|') -cne ($copy -join '|') -or ($before -join '|') -cne ($after -join '|')) {
            throw "A fonte e a cópia de saves divergem. Confira $stage."
        }
        $before | Set-Content -LiteralPath (Join-Path $stage 'MANIFESTO.sha256')
        $source | Set-Content -LiteralPath (Join-Path $stage 'ORIGEM.txt')
        [IO.Directory]::Move($stage, $base)
    }
    $manifest = @(Get-Content -LiteralPath (Join-Path $base 'MANIFESTO.sha256'))
    if (-not $manifest.Count -or ($manifest -join '|') -cne (@(Get-NgTree (Join-Path $base 'data')) -join '|')) {
        throw "Save-base NG diverge do manifesto em $base."
    }
    $base
}

function Get-NgIntocados {
    foreach ($file in @(Get-ChildItem -LiteralPath $script:NvidiaDrs -File -Force |
        Where-Object Name -Match '^nvdrs(?:db\d+|sel)\.bin$' | Sort-Object Name)) {
        "perfil-nvidia|$((Get-FileHash -LiteralPath $file.FullName).Hash) *$($file.Name)"
    }
    foreach ($row in (Get-NgTree $script:Original)) { "saves-sant-vi|$row" }
    foreach ($row in (Get-NgTree (Join-Path $script:CnfRoot 'save-base\data'))) { "saves-cnf|$row" }
}
