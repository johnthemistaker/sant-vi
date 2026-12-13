#Requires -Version 7.5
$ErrorActionPreference = 'Stop'
$vereda = 'C:/Users/joaop/Projetos/Lancador'
. "$vereda/procedimento.ps1"
. "$vereda/save-isolado.ps1"
Confirmar-PCDisponivel
$lab = 'C:/Sant-VI-dev/vodka-20261210'
$dst = 'C:/Sant-VI-dev/comparativo-20261210'
$stock = "$lab/instancias/A-original"
$oldSlot = 'C:/Users/joaop/Projetos/Sant-VI/forks/vodka-0.4.15/data/7952987A'
$modelSlot = 'C:/Users/joaop/Projetos/Sant-VI/laboratorio/Larp-agua/data-modelo-70pct/7952987A'
$current = (Get-Item -LiteralPath "$oldSlot/saves").ResolveLinkTarget($true)
if (!$current -or !$current.Exists) { throw 'Save atual indisponível' }
$config = Get-Content -LiteralPath "$stock/origem.json" -Raw | ConvertFrom-Json
if ((Hash-Arquivo $config.title) -ne $config.title_sha256) { throw 'Imagem do título divergiu' }
$source = 'S:/Sant-VI-dev/vodka-20261210/vo052-src'
$compiled = 'S:/Sant-VI-dev/vodka-20261210/target-vo052/release/vodka.exe'
$compiledCommit = git -C $source rev-parse HEAD
if ($LASTEXITCODE -or (git -C $source status --porcelain)) { throw 'Fonte instrumentada divergiu' }
$arms = @(
    @{ Name='vodka-0.5.2'; Prefix='LARP'; Zip='vodka-win64.zip'; Hash='659a120aa4ff25b19b3583ebfadd97192c55f950f0a72569b39c22de8cc32a91'; ReleaseCommit='9ce1d887eb00ee79cb7f100540f69634b7e74a04'; RuntimeCommit=$compiledCommit; Exe='vodka.exe'; Warmup='prepare-shaders' },
    @{ Name='clancy-1.7.5'; Prefix='CLANCY'; Zip='Clancy-1.7.5.zip'; Hash='9577c90a5d683fa9e12dbfce07d8e799d3afef7d8b1b80e25d7e9955d2912fcb'; ReleaseCommit='fa05f2fd4d6a73352b525dcd40aa8b2179fa9c86'; RuntimeCommit='fa05f2fd4d6a73352b525dcd40aa8b2179fa9c86'; Exe='clancy.exe'; Warmup='first execution' }
)
foreach ($arm in $arms) {
    $instancePath = "$dst/$($arm.Name)"
    Confirmar-Caminho $instancePath
    $zip = "$PSScriptRoot/releases/$($arm.Zip)"
    if ((Hash-Arquivo $zip) -ne $arm.Hash) { throw "Release divergiu: $zip" }
    $unpacked = "$PSScriptRoot/releases/$($arm.Name)-extraida"
    if (!(Test-Path -LiteralPath $unpacked)) { Expand-Archive -LiteralPath $zip -DestinationPath $unpacked }
    Confirmar-Arvore $unpacked
    if (Test-Path -LiteralPath "$instancePath/origem.json") { throw "Instância já preparada: $instancePath" }
    $bin = "$instancePath/bin"
    [void][IO.Directory]::CreateDirectory($bin)
    if ($arm.Prefix -eq 'LARP') {
        Copy-Item -LiteralPath $compiled -Destination "$bin/vodka.exe"
        Copy-Item -LiteralPath "$unpacked/shader-replace" -Destination $bin -Recurse
        if (Test-Path -LiteralPath "$stock/bin/bindings.ini") {
            Copy-Item -LiteralPath "$stock/bin/bindings.ini" -Destination $bin
        }
    } else {
        foreach ($entry in Get-ChildItem -LiteralPath "$unpacked/bin" -Force) {
            Copy-Item -LiteralPath $entry.FullName -Destination $bin -Recurse
        }
        if ((Hash-Arquivo "$unpacked/bin/clancy.exe") -ne (Hash-Arquivo "$bin/clancy.exe")) {
            throw 'Executável oficial do Clancy divergiu'
        }
    }
    foreach ($runtime in 'D3D12','dlss','streamline') {
        $dest = "$bin/$runtime"
        [void][IO.Directory]::CreateDirectory($dest)
        foreach ($file in Get-ChildItem -LiteralPath "$stock/bin/$runtime" -File -Filter '*.dll') {
            $out = Join-Path $dest $file.Name
            if (!(Test-Path -LiteralPath $out)) {
                Copy-Item -LiteralPath $file.FullName -Destination $out
            }
            if ((Hash-Arquivo $file.FullName) -ne (Hash-Arquivo $out)) { throw "DLL não pareada: $out" }
        }
    }
    foreach ($data in 'cache','temp') { [void][IO.Directory]::CreateDirectory("$instancePath/$data") }
    Copiar-DadosPartidaIsolada "$instancePath/data-70" "$modelSlot/saves" "$modelSlot/storage" "$stock/data/7952987A/settings.ini"
    Copiar-DadosPartidaIsolada "$instancePath/data-atual" $current.FullName "$oldSlot/storage" "$oldSlot/settings.ini"
    $exe = "$bin/$($arm.Exe)"
    $profile = [ordered]@{
        arm = $arm.Name
        prefix = $arm.Prefix
        release_commit = $arm.ReleaseCommit
        runtime_commit = $arm.RuntimeCommit
        archive_sha256 = $arm.Hash
        binary = $exe
        exe_sha256 = Hash-Arquivo $exe
        title = $config.title
        title_sha256 = $config.title_sha256
        warmup = $arm.Warmup
        runtime_files = @(Get-ChildItem -LiteralPath $bin -Recurse -File -Filter '*.dll' | Get-FileHash | Select-Object Path,Hash)
    }
    $profile | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath "$instancePath/origem.json" -Encoding utf8
    "$exe $($profile.exe_sha256)"
}
exit 0
