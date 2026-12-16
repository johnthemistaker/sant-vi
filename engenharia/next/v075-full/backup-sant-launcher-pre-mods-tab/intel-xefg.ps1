$intelXeFGUrl = 'https://github.com/intel/xess/releases/download/v3.0.2/XeSS_SDK_3.0.2.zip'
$intelXeFGZipSha = '88B8A373F30E33F3558A77A93E634F11B8132FC3047EA1A8EDEEAD32B8471990'
$intelXeFGFicheiros = [ordered]@{
    'libxess_fg.dll' = 'EC5E0C65E075570C6EDE72618BB666D0BE0C2E10B2EA9762C0FE8CB8E375AB27'
    'libxell.dll' = 'D2030DCD694FDA8F2EC7E044B13E6DB8F0B56D4BA9113A5EFAD334E3F3DED8C7'
}
$intelXeSSSrSha = '251659DD84A3E84DE67C886A4186E01F3ECA49B00641906FE38BB6B807E5D5B7'
$intelXeFGPasta = Join-Path $PSScriptRoot 'sdk\intel\xefg-3.0.2'
# The installed SDK reported one interpolation on the default D3D12 adapter.
$intelXeFGMaxFactor = 2

function Ler-ReceitaIntelXeFGLocal($Item) {
    if ($Item.id -cnotmatch '^[a-z0-9]+(?:-[a-z0-9]+)*$') { return }
    $raiz = Join-Path $PSScriptRoot 'fg\xefg-local'
    $registro = Join-Path $raiz "$($Item.id).json"
    Confirmar-Caminho $registro
    if (!(Test-Path -LiteralPath $registro -PathType Leaf)) { return }
    $meta = Get-Content -LiteralPath $registro -Raw | ConvertFrom-Json -AsHashtable
    if ($meta.baseCommit -cne $Item.commit -or $meta.baseSha256 -ine $Item.sha256 -or
        $meta.commit -cnotmatch '^[0-9a-f]{40}$' -or $meta.sha256 -cnotmatch '^[A-F0-9]{64}$' -or
        $meta.sdk -cne '3.0.2' -or $meta.arquivos -isnot [Collections.IDictionary]) {
        throw 'Receita XeFG vinculada a outra revisão ou inválida.'
    }
    $bin = Join-Path $raiz "$($Item.id)\$($meta.sha256)\bin"
    $nome = $meta.binario ?? "$($Item.id)-xefg.exe"
    if ($nome -cne "$($Item.id)-xefg.exe" -and $nome -cne [IO.Path]::GetFileName($Item.exe)) {
        throw 'Nome de executável XeSS inválido.'
    }
    $exe = Join-Path $bin $nome
    [pscustomobject]@{ Meta=$meta; Bin=$bin; Exe=$exe; SHA=$meta.sha256 }
}

function Testar-ReceitaIntelXeFG($Item) {
    return (Testar-IntelXeNativo $Item $false) -or [bool](Ler-ReceitaIntelXeFGLocal $Item)
}

function Testar-IntelXeNativo($Item, [bool]$SR) {
    if (!$Item.forks) { return $false }
    $matrix = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'capacidades-builds.json') -Raw | ConvertFrom-Json -AsHashtable
    $build = $matrix.builds[$Item.commit]
    if (!$build -or $build.repo -cne $Item.forks.repo) { return $false }
    if ($SR) { return 'xess' -cin $build.fields.upscaler.values }
    return $build.backends.Contains('xefg-sdk-3.0.2')
}

function Confirmar-IntelXeFG([string]$Pasta, [switch]$ConferirAssinatura) {
    foreach ($nome in $intelXeFGFicheiros.Keys) {
        Confirmar-DllIntel (Join-Path $Pasta $nome) $intelXeFGFicheiros[$nome] -ConferirAssinatura:$ConferirAssinatura
    }
}

function Confirmar-DllIntel([string]$Dll, [string]$SHA, [switch]$ConferirAssinatura) {
    Confirmar-Caminho $Dll
    if (!(Test-Path -LiteralPath $Dll -PathType Leaf) -or (Hash-Arquivo $Dll) -cne $SHA) {
        throw "SDK Intel XeSS ausente ou com SHA-256 divergente: $Dll"
    }
    if ($ConferirAssinatura) {
        $assinatura = Get-AuthenticodeSignature -LiteralPath $Dll
        if ($assinatura.Status -ne 'Valid' -or $assinatura.SignerCertificate.Subject -notmatch '(?:^|,\s*)O=Intel Corporation(?:,|$)') {
            throw "Assinatura Intel inválida em $Dll."
        }
    }
}

function Confirmar-FatorIntelXeFG([int]$Fator) {
    if ($Fator -lt 2 -or $Fator -gt $intelXeFGMaxFactor) {
        throw "XeFG aceita 2× neste adaptador. Multiplicador solicitado: $Fator."
    }
}

function Resolver-IntelXeFGLocal($Item, [int]$Fator) {
    Resolver-IntelXe $Item $Fator $false -ForcarLocal
}

function Resolver-IntelXe($Item, [int]$Fator, [bool]$SR, [switch]$ForcarLocal) {
    if ($Fator) {
        Confirmar-FatorIntelXeFG $Fator
        Confirmar-IntelXeFG $intelXeFGPasta
    }
    if ($SR) {
        Confirmar-DllIntel (Join-Path $intelXeFGPasta 'libxess.dll') $intelXeSSSrSha
    }
    $prefix = if ($Item.forks) { $Item.forks.prefixo } else { 'LARP' }
    $baseBin = Split-Path -Parent $Item.exe
    $ambienteIntel = @{"${prefix}_XESS_PATH"=$intelXeFGPasta; "${prefix}_LOG"='info'}
    if ($Fator) {
        $ambienteIntel["${prefix}_XESS_FG"] = [string]$Fator
        $ambienteIntel["${prefix}_FRAME_GENERATION"] = 'off'
    }
    if ($SR) { $ambienteIntel["${prefix}_UPSCALER"] = 'xess' }
    if ($SR -and !$Fator -and $Item.id -ceq 'fg-nativo') {
        $ambienteIntel['LARP_FG_BACKEND'] = 'ngx'
        $ambienteIntel['LARP_FG_PACE_UNIFORM'] = '1'
        $ambienteIntel['LARP_FG_PRESENT_STATS'] = '1'
    }
    $armazem = if ($Item.manifestoStore) { $Item.manifestoStore } else { $script:armazem }
    $armazem = Join-Path $armazem 'fg-xefg'
    if (!$ForcarLocal -and (!$Fator -or (Testar-IntelXeNativo $Item $false)) -and (!$SR -or (Testar-IntelXeNativo $Item $true))) {
        return [pscustomobject]@{ Exe=$Item.exe; SHA=$Item.sha256; Armazem=$armazem; Ambiente=$ambienteIntel }
    }
    $receita = Ler-ReceitaIntelXeFGLocal $Item
    if (!$receita -or ($SR -and $receita.Meta.sr -ne $true)) { throw 'Variante Intel XeSS ausente para esta revisão.' }
    Confirmar-Caminho $Item.exe
    Confirmar-Caminho $receita.Exe
    Confirmar-Arvore $receita.Bin
    if ((Hash-Arquivo $Item.exe) -ine $Item.sha256 -or
        (Hash-Arquivo $receita.Exe) -cne $receita.SHA) { throw 'SHA-256 da build base ou da variante XeFG divergente.' }
    foreach ($nome in $receita.Meta.arquivos.Keys) {
        if ($nome -cnotmatch '^(?:D3D12/)?[A-Za-z0-9_.-]+\.(?:dll|ini)$') { throw "Dependência XeFG inválida: $nome" }
        $copia = Join-Path $receita.Bin $nome
        $origem = Join-Path $baseBin $nome
        Confirmar-Caminho $copia
        Confirmar-Caminho $origem
        $sha = $receita.Meta.arquivos[$nome]
        if ($sha -cnotmatch '^[A-F0-9]{64}$' -or (Hash-Arquivo $copia) -cne $sha -or (Hash-Arquivo $origem) -cne $sha) {
            throw "Dependência XeFG divergente: $nome"
        }
    }
    if (!$receita.Meta.arquivos.Contains('D3D12/D3D12Core.dll')) { throw 'D3D12Core.dll ausente do inventário XeFG.' }
    $presentes = @(Get-ChildItem -LiteralPath $receita.Bin -Recurse -Force -File | Where-Object FullName -ne $receita.Exe)
    if ($presentes.Count -ne $receita.Meta.arquivos.Count) { throw 'Inventário XeFG divergente.' }
    $ambienteIntel["${prefix}_SHADER_REPLACE"] = Join-Path $baseBin 'shader-replace'
    $receita | Add-Member -NotePropertyMembers @{ Armazem=$armazem; Ambiente=$ambienteIntel } -PassThru
}

function Ler-EstadoIntelXeFG([string]$Linha) {
    $limpa = $Linha -replace '\x1b\[[0-?]*[ -/]*[@-~]', ''
    if ($limpa -match 'XeFG: SDK reported generated frames|XeSS frame generation: generating\b(?! failed)') {
        return 'XeFG informou quadros gerados durante a sessão.'
    }
    if ($limpa -match 'XeFG: SDK swap chain initialized|XeSS frame generation: its swap chain presents') {
        return 'XeFG inicializado. Aguardando confirmação de quadros gerados.'
    }
    if ($limpa -match 'XeFG: initialization failed|XeSS frame generation: not loaded|XeSS frame generation: its swap chain could not be made') {
        return 'XeFG indisponível. O runtime passou a apresentar quadros originais.'
    }
    if ($limpa -match 'XeFG: generation paused') {
        return 'XeFG pausou a geração. Consulte o motivo no log.'
    }
}

function Preparar-IntelXeFG($Item) {
    if (!(Testar-ReceitaIntelXeFG $Item)) {
        throw 'A receita de SDK ainda não foi verificada para esta build.'
    }
    if (Test-Path -LiteralPath $pausa) { throw 'A fila está pausada.' }
    Confirmar-PCDisponivel
    Confirmar-Caminho $intelXeFGPasta
    $dono = "owner=sant-launcher-intel-xefg pid=$PID"
    Entrar-Trava $dono $false
    $staging = "$intelXeFGPasta.partial-$([guid]::NewGuid().ToString('N'))"
    try {
        if (Test-Path -LiteralPath $pausa) { throw 'A fila está pausada.' }
        Confirmar-PCDisponivel
        $existe = Test-Path -LiteralPath $intelXeFGPasta
        $destinoSr = Join-Path $intelXeFGPasta 'libxess.dll'
        if ($existe) {
            Confirmar-IntelXeFG $intelXeFGPasta -ConferirAssinatura
            if (Test-Path -LiteralPath $destinoSr) {
                Confirmar-DllIntel $destinoSr $intelXeSSSrSha -ConferirAssinatura
                return
            }
        }
        Confirmar-EspacoLivre $staging 256MB
        $null = [IO.Directory]::CreateDirectory($staging)
        $zip = Join-Path $staging 'XeSS_SDK_3.0.2.zip'
        $ProgressPreference = 'SilentlyContinue'
        Invoke-WebRequest $intelXeFGUrl -UserAgent 'release-inventory' -TimeoutSec 60 -OutFile $zip
        if ((Hash-Arquivo $zip) -cne $intelXeFGZipSha) { throw 'SHA-256 do ZIP da Intel diverge do publicado.' }
        $arquivo = [IO.Compression.ZipFile]::OpenRead($zip)
        try {
            foreach ($nome in @($intelXeFGFicheiros.Keys) + 'libxess.dll') {
                $entry = $arquivo.GetEntry("bin/$nome")
                if (!$entry) { throw "DLL ausente do ZIP oficial: $nome" }
                [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, (Join-Path $staging $nome))
            }
        } finally { $arquivo.Dispose() }
        [IO.File]::Delete($zip)
        Confirmar-IntelXeFG $staging -ConferirAssinatura
        $sr = Join-Path $staging 'libxess.dll'
        Confirmar-DllIntel $sr $intelXeSSSrSha -ConferirAssinatura
        if (Test-Path -LiteralPath $pausa) { throw 'A fila está pausada.' }
        Confirmar-PCDisponivel
        if ($existe) { Copiar-Atomico $sr $destinoSr } else { [IO.Directory]::Move($staging, $intelXeFGPasta) }
    } finally {
        try {
            if ([IO.Path]::GetDirectoryName($staging) -ieq (Split-Path $intelXeFGPasta) -and
                $staging.StartsWith("$intelXeFGPasta.partial-", 'OrdinalIgnoreCase') -and (Test-Path -LiteralPath $staging)) {
                Confirmar-Caminho $staging
                Confirmar-Arvore $staging
                [IO.Directory]::Delete($staging, $true)
            }
        } finally { Remover-MarcadorProprio $trava $dono }
    }
}
