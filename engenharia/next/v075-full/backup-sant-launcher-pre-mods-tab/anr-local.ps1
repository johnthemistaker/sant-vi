# Shared by the real fork and Ciclo 1 launch procedures.
function Ler-EstadoAnr([string]$Linha) {
    $limpa = $Linha -replace '\x1b\[[0-?]*[ -/]*[@-~]', ''
    if ($limpa -notlike '*ANR FG:*') { return }
    if ($limpa -match 'first (?:native )?interpolation (?:batch )?submitted') {
        return 'A Apex enviou o primeiro lote de interpolação à fila gráfica.'
    }
    if ($limpa -match 'using (?:native )?NGX|falling back to native NGX|native NGX is the fallback') {
        return 'O runtime informou fallback para NGX.'
    }
    if ($limpa -match 'presenting original frames without FG') {
        return 'A Apex falhou. O runtime apresentou os quadros originais.'
    }
}

function Resolver-AnrLocal($Item) {
    if ($Item.id -cnotin 'ciclo1','fork-vodka-v0-4-8','larpcity-v1-3-0') { throw 'Entrada sem receita ANR local.' }
    $raizAnr = Join-Path $PSScriptRoot 'fg\anr-local'
    $registro = Join-Path $raizAnr "$($Item.id).json"
    Confirmar-Caminho $registro
    if (!(Test-Path -LiteralPath $registro -PathType Leaf)) { throw 'Receita ANR local ausente.' }
    $meta = Get-Content -LiteralPath $registro -Raw | ConvertFrom-Json -AsHashtable
    if ($meta.baseCommit -cne $Item.commit -or $meta.baseSha256 -ine $Item.sha256 -or
        $meta.commit -cnotmatch '^[0-9a-f]{40}$' -or $meta.sha256 -cnotmatch '^[A-F0-9]{64}$' -or
        $meta.dllSha256 -cnotmatch '^[A-F0-9]{64}$' -or $meta.arquivos -isnot [Collections.IDictionary]) {
        throw 'Receita ANR vinculada a outra revisão ou inválida.'
    }
    Confirmar-Caminho $Item.exe
    if ((Hash-Arquivo $Item.exe) -ine $Item.sha256) { throw 'Executável padrão divergente.' }
    $pasta = Join-Path $raizAnr "$($Item.id)\$($meta.sha256)"
    $bin = Join-Path $pasta 'bin'
    $exe = Join-Path $bin "$($Item.id)-anr.exe"
    $apex = Join-Path $PSScriptRoot 'sdk\apex\FG-V.B20\dlssg\nvngx_dlssg.dll'
    Confirmar-Caminho $exe
    Confirmar-Caminho $apex
    if ((Hash-Arquivo $exe) -ine $meta.sha256 -or (Hash-Arquivo $apex) -ine $meta.dllSha256) {
        throw 'Executável da variante ou DLL da Apex ausente ou divergente.'
    }
    Confirmar-Arvore $bin
    foreach ($necessario in 'D3D12/D3D12Core.dll','dlss/nvngx_dlss.dll','dlss/nvngx_dlssg.dll') {
        if (!$meta.arquivos.Contains($necessario)) { throw "Dependência ANR sem SHA-256: $necessario" }
    }
    $instalados = @(Get-ChildItem -LiteralPath $bin -File -Recurse -Force |
        Where-Object FullName -ne $exe | ForEach-Object { [IO.Path]::GetRelativePath($bin, $_.FullName).Replace('\','/') })
    if ($instalados.Count -ne $meta.arquivos.Count) { throw 'Inventário de dependências ANR divergente.' }
    foreach ($relativo in $instalados) {
        $sha = $meta.arquivos[$relativo]
        if ($sha -cnotmatch '^[A-F0-9]{64}$' -or (Hash-Arquivo (Join-Path $bin $relativo)) -ine $sha) {
            throw "Dependência ANR ausente ou divergente: $relativo"
        }
    }
    $binBase = Split-Path -Parent $Item.exe
    $replaceBase = Join-Path $binBase 'shader-replace'
    Confirmar-Caminho $replaceBase
    Confirmar-Arvore $replaceBase
    $replaceReceita = @($meta.arquivos.Keys | Where-Object { $_ -clike 'shader-replace/*' })
    $replaceInstalados = @(Get-ChildItem -LiteralPath $replaceBase -Recurse -File -Force)
    if (!$replaceReceita.Count -or $replaceReceita.Count -ne $replaceInstalados.Count) {
        throw 'O inventário de shader-replace da base diverge da variante ANR.'
    }
    foreach ($arquivo in $replaceInstalados) {
        $relativo = [IO.Path]::GetRelativePath($binBase, $arquivo.FullName).Replace('\','/')
        if ((Hash-Arquivo $arquivo.FullName) -ine $meta.arquivos[$relativo]) {
            throw "Shader de substituição divergente na base ANR: $relativo"
        }
    }
    $armazem = Join-Path $pasta 'manifestos'
    Confirmar-Caminho $armazem
    [pscustomobject]@{
        Exe=$exe; SHA=$meta.sha256; Commit=$meta.commit; Apex=$apex
        Armazem=$armazem
        Ambiente=@{
            LARP_DLSS_PATH=(Join-Path $bin 'dlss')
            LARP_FSR_PATH=(Join-Path $bin 'fsr')
            LARP_SHADER_REPLACE=$replaceBase
            LARP_FG_BACKEND='anr'
            LARP_ANR_PATH=$apex
            LARP_FRAME_GENERATOR='dlss'
            LARP_FRAME_GENERATION='2x'
            LARP_LOG='info'
        }
    }
}
