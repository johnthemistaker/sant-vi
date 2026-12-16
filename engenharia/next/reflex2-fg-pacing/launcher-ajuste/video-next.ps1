# Configurações da Next no Sant Launcher. Não grava o INI, o cache nem o save.
function Ler-OpcoesVideoNext([string]$Texto, [int]$IntelXeFG=0, [bool]$IntelXeSS=$false) {
    $picture = @{}
    $secao = ''
    foreach ($linha in $Texto -split '\r?\n') {
        $linha = ($linha -split '[#;]',2)[0].Trim()
        if ($linha -match '^\[([^\]]+)\]$') { $secao = $Matches[1].Trim(); continue }
        if ($secao -eq 'picture' -and $linha -match '^([a-z0-9_]+)\s*=\s*(.*)$') {
            $picture[$Matches[1]] = $Matches[2].Trim().ToLowerInvariant()
        }
    }
    # Os mesmos padrões usados pelo launcher para INIs antigos sem estas chaves.
    foreach ($entry in @{'upscaler'='dlss'; 'frame_generator'='dlss'; 'frame_generation'='off';
        'reflex'='boost'; 'frame_warp'='off'; 'ray_reconstruction'='off'}.GetEnumerator()) {
        if (!$picture[$entry.Key] -or $picture[$entry.Key] -eq 'default') { $picture[$entry.Key] = $entry.Value }
    }
    $envVideo = @{}
    $escalas = @{
        'native'='1'; 'ultra quality'='0.77'; 'quality'='0.6666666666666666'
        'balanced'='0.58'; 'performance'='0.5'; 'ultra performance'='0.3333333333333333'
    }
    if ($IntelXeSS) { $picture.upscaler = 'xess' }
    if ($IntelXeFG) {
        $picture.frame_generator='xess'
        $picture.frame_generation="$($IntelXeFG)x"
    }
    $opcoes = @{
        upscaler = @('LARP_UPSCALER','dlss','xess','off')
        frame_generator = @('LARP_FRAME_GENERATOR','xess','dlss')
        frame_generation = @('LARP_FRAME_GENERATION','off','2x','3x','4x')
        ray_reconstruction = @('LARP_RR','on','off')
        reflex = @('LARP_REFLEX','on','off','boost')
        frame_warp = @('LARP_FRAME_WARP','on','off')
        frame_rate = @('LARP_FRAME_RATE','20','30','40','60')
    }
    foreach ($chave in $opcoes.Keys) {
        $valor = $picture[$chave]
        if (!$valor -or $valor -eq 'default') { continue }
        $flag,$permitidos = $opcoes[$chave]
        if ($valor -notin $permitidos) { throw "Sant-VI Next não suporta $chave=$valor nesta instalação." }
        $envVideo[$flag] = $valor
    }
    if ($picture.resolution -and $picture.resolution -ne 'default') {
        if ($picture.resolution -notmatch '^\d{3,5}x\d{3,5}$') { throw 'Resolução inválida.' }
        $envVideo.LARP_RESOLUTION = $picture.resolution
    }
    if ($picture.upscaler_mode -and $picture.upscaler_mode -ne 'default') {
        if (!$escalas.Contains($picture.upscaler_mode)) { throw 'Modo de upscaling inválido.' }
        $envVideo.LARP_UPSCALER_SCALE = $escalas[$picture.upscaler_mode]
    }
    $fg = $envVideo.LARP_FRAME_GENERATION -in '2x','3x','4x'
    $intel = $fg -and $envVideo.LARP_FRAME_GENERATOR -eq 'xess'
    if ($intel -and $envVideo.LARP_FRAME_GENERATION -ne '2x') { throw 'Na RTX 5060 Ti, XeFG suporta até 2x.' }
    if ($fg -and $envVideo.LARP_UPSCALER -eq 'off') { throw 'Ative DLSS ou XeSS antes de gerar quadros.' }
    if ($envVideo.LARP_RR -eq 'on' -and $envVideo.LARP_UPSCALER -ne 'dlss') { throw 'Ray Reconstruction requer DLSS.' }
    if ($envVideo.LARP_FRAME_WARP -eq 'on') {
        # Reflex 2 Frame Warp pausa sozinho enquanto DLSS-G ou XeFG geram quadros
        # (SantVi 7cb5b2d9). A combinação só existe como experimento manual:
        # LARP_FRAME_WARP_WITH_FG=1 no ambiente, nunca pelo plano do launcher.
        if ($fg -and !$intel) { $envVideo.LARP_FRAME_GENERATOR = 'dlss' }
        if ($envVideo.LARP_REFLEX -eq 'off' -or $envVideo.LARP_UPSCALER -ne 'dlss') { throw 'Reflex 2 requer Reflex e DLSS ativos.' }
    }
    if ($intel) { $envVideo.LARP_XESS_FG='2' }
    return $envVideo
}

function Confirmar-BibliotecasVideoNext($Opcoes, $Build, [string]$Raiz) {
    $libs = @()
    if ($Opcoes.LARP_UPSCALER -eq 'dlss') { $libs += 'dlss/nvngx_dlss.dll' }
    if ($Opcoes.LARP_RR -eq 'on') { $libs += 'dlss/nvngx_dlssd.dll' }
    if ($Opcoes.LARP_FRAME_WARP -eq 'on') { $libs += 'dlss/nvngx_latewarp.dll' }
    if ($Opcoes.LARP_UPSCALER -eq 'xess') { $libs += 'xess/libxess.dll' }
    if ($Opcoes.LARP_XESS_FG) { $libs += 'xess/libxell.dll','xess/libxess_fg.dll' }
    elseif ($Opcoes.LARP_FRAME_GENERATION -in '2x','3x','4x') {
        $libs += 'streamline/sl.common.dll','streamline/sl.dlss_g.dll','streamline/sl.interposer.dll',
                 'streamline/sl.pcl.dll','streamline/sl.reflex.dll','streamline/nvngx_dlssg.dll'
    }
    foreach ($dll in $libs) {
        $key = "bin/$dll"
        $path = Join-Path $Raiz $key
        Confirmar-Caminho $path
        if (!$Build.files[$key] -or !(Test-Path -LiteralPath $path -PathType Leaf) -or
            (Hash-Arquivo $path) -ine $Build.files[$key]) { throw "Biblioteca ausente ou divergente na Next — $dll" }
    }
}

# Apenas parâmetros explícitos substituem o INI; o plano derivado nunca é despachado.
function Montar-AmbienteVideoNext($Base, [int]$IntelXeFG=0, [bool]$IntelXeSS=$false) {
    $envio = $Base.Clone()
    $envio.LARP_NEXT_INI = '1'
    if ($IntelXeSS) { $envio.LARP_UPSCALER = 'xess' }
    if ($IntelXeFG) {
        $envio.LARP_FRAME_GENERATOR = 'xess'
        $envio.LARP_FRAME_GENERATION = "$($IntelXeFG)x"
        $envio.LARP_XESS_FG = [string]$IntelXeFG
    }
    return $envio
}
