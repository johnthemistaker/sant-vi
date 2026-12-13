
$ErrorActionPreference='Stop'
$vereda='C:\Users\joaop\Projetos\Lancador'
. (Join-Path $vereda 'procedimento.ps1')
. (Join-Path $vereda 'intel-xefg.ps1')
. (Join-Path $vereda 'fork-compatibilidade.ps1')
$root=$PSScriptRoot
$versions=[ordered]@{
    'fork-clancy-v1-7-5'='clancy-175'
    'fork-clancy-v1-7-1-test-1'='clancy-171'
    'fork-vodka-v0-4-15'='vodka-0415'
    'ciclo1'='ciclo1'
    'fg-streamline'='ciclo1'
    'fg-nativo'='fg-nativo'
}
$dono="owner=vereda-instalar-xess pid=$PID"
Entrar-Trava $dono $false
try {
    Confirmar-PCDisponivel
    $catalog=@(Ler-Catalogo)
    $commits=@{}
    $recipes=@{}
    foreach ($id in $versions.Keys) {
        $name=$versions[$id]
        $item=$catalog | Where-Object id -CEQ $id
        $built=Join-Path $root "binarios\$name.exe"
        if (!$item -or !(Test-Path -LiteralPath $built -PathType Leaf)) { throw "Build ou entrada ausente: $id" }
        $source=Join-Path $root $name
        if (!$commits[$name]) {
            $work=@(& git -C $source status --porcelain)
            if ($LASTEXITCODE) { throw "Não foi possível ler $name." }
            if ($work.Count) {
                & git -C $source add -- apps crates
                if ($LASTEXITCODE) { throw "Falha ao registrar alterações XeSS em $name." }
                & git -C $source -c user.name='Vereda' -c user.email='vereda@localhost' commit -m 'Port Intel XeSS for Vereda'
                if ($LASTEXITCODE) { throw "Falha ao registrar revisão XeSS em $name." }
            }
            $commits[$name]=(& git -C $source rev-parse HEAD).Trim()
        }
        & git -C $source merge-base --is-ancestor $item.commit $commits[$name]
        if ($LASTEXITCODE) { throw "A variante diverge da linhagem de $id." }
        if ((Hash-Arquivo $item.exe) -ine $item.sha256) { throw "Build base divergiu: $id." }
        $folder=Join-Path $vereda 'fg\xefg-local'
        $sha=Hash-Arquivo $built
        $bin=Join-Path $folder "$id\$sha\bin"
        Confirmar-Caminho $bin
        [void][IO.Directory]::CreateDirectory($bin)
        $baseBin=Split-Path -Parent $item.exe
        $assets=[ordered]@{}
        foreach ($rel in 'D3D12/D3D12Core.dll','D3D12/d3d12SDKLayers.dll','msvcp140.dll','vcruntime140.dll','vcruntime140_1.dll','bindings.ini','SDL3.dll') {
            $from=Join-Path $baseBin $rel
            if (!(Test-Path -LiteralPath $from -PathType Leaf)) { continue }
            Confirmar-Caminho $from
            $to=Join-Path $bin $rel
            Confirmar-Caminho $to
            [void][IO.Directory]::CreateDirectory((Split-Path -Parent $to))
            $assets[$rel]=Hash-Arquivo $from
            if (!(Test-Path -LiteralPath $to -PathType Leaf)) { Copiar-Atomico $from $to }
            if ((Hash-Arquivo $to) -cne $assets[$rel]) { throw "Cópia divergente: $to" }
        }
        if (!$assets.Contains('D3D12/D3D12Core.dll')) { throw "D3D12Core.dll ausente: $id." }
        $binaryName=Split-Path -Leaf $item.exe
        $exe=Join-Path $bin $binaryName
        if (!(Test-Path -LiteralPath $exe -PathType Leaf)) { Copiar-Atomico $built $exe }
        if ((Hash-Arquivo $exe) -cne $sha) { throw "Executável divergente: $id." }
        Testar-CliFork $exe ([bool]$item.forks.preloadOffline)
        $recipes[$id]=[ordered]@{
            baseCommit=$item.commit; baseSha256=$item.sha256; commit=$commits[$name]; sha256=$sha
            binario=$binaryName; sdk='3.0.2'; sr=$true; arquivos=$assets
        }
    }
    foreach ($id in $recipes.Keys) {
        $recipe=Join-Path $folder "$id.json"
        Confirmar-Caminho $recipe
        if ((Test-Path -LiteralPath $recipe) -and !(Test-Path -LiteralPath "$recipe.antes-xess-sr.bak")) {
            Copiar-Atomico $recipe "$recipe.antes-xess-sr.bak"
        }
        $tmp="$recipe.$PID.tmp"
        try {
            [IO.File]::WriteAllText($tmp, ($recipes[$id] | ConvertTo-Json -Depth 6))
            [IO.File]::Move($tmp,$recipe,$true)
        } finally { [IO.File]::Delete($tmp) }
        Write-Host "$id variante XeSS instalada."
    }
} finally { Remover-MarcadorProprio $trava $dono }
