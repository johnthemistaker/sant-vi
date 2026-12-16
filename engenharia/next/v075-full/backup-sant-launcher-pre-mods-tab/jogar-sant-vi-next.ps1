#Requires -Version 7.5
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Config,
    [ValidateSet('seco','teste-seco','partida','preload','backup','preparar-70pct','restaurar-70pct')][string]$Modo = 'seco',
    [ValidateSet('','series-s','series-x')][string]$Console = '',
    [ValidateRange(2,4)][int]$IntelXeFG,
    [switch]$IntelXeSS,
    [switch]$Seco,
    [ValidateSet('meu','70pct')][string]$PerfilSave = 'meu',
    [ValidateSet('desativado','ativado')][string]$ModoMods = 'desativado'
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'procedimento.ps1')

. (Join-Path $PSScriptRoot 'video-next.ps1')
try {
    $isolado = $PerfilSave -eq '70pct'
    $simular = $Seco -or $Modo -in 'seco','teste-seco'
    $restaurar = $Modo -eq 'restaurar-70pct'
    if (!$isolado -and $Modo -in 'preparar-70pct','restaurar-70pct') {
        throw 'Esta operação exige -PerfilSave 70pct.'
    }
    if ($isolado) { . (Join-Path $PSScriptRoot 'save-next.ps1') }
    $item = Ler-Catalogo | Where-Object id -CEQ 'sant-vi-next'
    if (!$item -or $item.console -cnotin 'series-x','series-s') { throw 'Console inválido no catálogo da Next.' }
    $consoleEfetivo = if ($Console) { $Console.ToLowerInvariant() } else { $item.console }
    $pool = [string]$item.streamBudget
    if ($pool -cnotmatch '^(?:default|[1-9][0-9]{0,6})$' -or ($pool -ne 'default' -and [int]$pool -gt 1048576)) {
        throw 'Pool inválido. Use default ou um inteiro positivo em MiB até 1048576.'
    }
    $raizNext = 'C:\Sant-VI-dev\Sant-VI-Next'
    $configEsperado = Join-Path $raizNext 'suporte\build.json'
    $perfil = Join-Path $raizNext 'suporte\perfil.json'
    $bin = Join-Path $raizNext 'bin'
    $exe = Join-Path $bin 'SantVi.exe'
    $diretorioPartida = Join-Path $raizNext 'partida'
    $cache = Join-Path $diretorioPartida 'cache'
    $raizSant = Join-Path (Split-Path $PSScriptRoot) 'Sant-VI'
    $instanciaLauncher = Join-Path $raizSant 'forks\sant-vi-next'
    $dados = Join-Path $instanciaLauncher 'data'
    $pastaTitulo = Join-Path $dados '7952987A'
    $settings = Join-Path $pastaTitulo 'settings.ini'
    $storage = Join-Path $pastaTitulo 'storage'
    $slots = Join-Path $pastaTitulo 'saves'
    $temporarios = Join-Path $raizNext 'temporarios'
    if ([IO.Path]::GetFullPath($Config) -ine $configEsperado -or $item.configCandidata -ine $configEsperado -or
        $item.exe -ine $exe -or $item.budgetDoOptions -or $item.taxaDoOptions -or
        $item.LARP_CACHE_DIR -ine $cache -or $item.ambiente.LARP_DATA_DIR -ine $dados -or !$item.galeriaCompartilhada) {
        throw 'O catálogo diverge da instalação Sant-VI Next do Sant Launcher.'
    }
    foreach ($path in $configEsperado,$perfil,$exe,$dados,$settings,$cache,$temporarios) {
        Confirmar-Caminho $path
    }
    $iniOrigem = $settings
    if (!$isolado) {
        Confirmar-Caminho $storage
        Confirmar-Caminho $saveComum
        if (!(Test-Path -LiteralPath $storage -PathType Container)) { throw "Galeria ausente: $storage" }
        $vinculo = Get-Item -LiteralPath $slots -Force
        if ($vinculo.LinkType -ne 'Junction' -or $vinculo.LinkTarget -ine $saveComum -or
            !(Test-Path -LiteralPath $saveComum -PathType Container)) {
            throw 'A junção de saves precisa apontar para o save pessoal do Sant Launcher.'
        }
        $indice = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'galeria-compartilhada.json') -Raw | ConvertFrom-Json
        if ($storage -notin $indice.pastas) { throw 'A galeria da Next está fora do índice compartilhado.' }
        $saveEfetivo = $vinculo.LinkTarget
    }
    $iniTexto = Get-Content -LiteralPath $settings -Raw
    $video = Ler-OpcoesVideoNext $iniTexto $IntelXeFG $IntelXeSS.IsPresent
    $build = Get-Content -LiteralPath $configEsperado -Raw | ConvertFrom-Json -AsHashtable
    if ($item.commit -cne $build.commit -or $item.sha256 -ine $build.files['bin/SantVi.exe'] -or
        (Hash-Arquivo $exe) -ine $item.sha256 -or (Hash-Arquivo $perfil) -ine $build.files['suporte/perfil.json']) {
        throw 'A identidade do executável ou do perfil do pacote diverge.'
    }
    $titulo = [IO.Path]::GetFullPath($build.title)
    $jogo = Split-Path $titulo
    $gameDir = (Get-Content -LiteralPath (Join-Path $instancia 'game-dir.txt') -TotalCount 1).Trim()
    Confirmar-Caminho $titulo
    if ($jogo -ine $gameDir -or [IO.Path]::GetFileName($titulo) -ine 'game_scarlett_master.exe' -or
        !(Test-Path -LiteralPath $titulo -PathType Leaf)) { throw 'Instalação do jogo divergente.' }

    $ambiente = Get-Content -LiteralPath $perfil -Raw | ConvertFrom-Json -AsHashtable
    # The standalone profile also contains its own picture settings.
    foreach ($option in 'RESOLUTION','UPSCALER','UPSCALER_SCALE','FRAME_RATE','FRAME_GENERATION','FRAME_GENERATOR','XESS_FG','RR','REFLEX','FRAME_WARP','FRAME_WARP_WITH_FG','NEXT_INI') {
        $ambiente.Remove("LARP_$option")
    }
    # Only tune settings supplied by the package. Bindings and INI controls
    # stay separate and the complete key set must still match the catalog.
    foreach ($key in @($ambiente.Keys)) {
        if ($key -ceq 'LARP_NVPROFILE_READONLY') { continue }
        $v = $item.ambiente[$key]
        if ($v -isnot [string] -or !$v.Trim() -or $v -match '[\x00\r\n]') { throw "Valor inválido para $key." }
        $ambiente[$key] = $v
    }
    $ambiente.LARP_XESS_PATH = Join-Path $bin 'xess'
    $ambiente.LARP_GAME_DIR = $jogo
    $ambiente.LARP_DATA_DIR = $dados
    $ambiente.LARP_CACHE_DIR = $cache
    $ambiente.LARP_SHADER_REPLACE = Join-Path $bin 'shader-replace'
    $ambiente.LARP_DLSS_PATH = Join-Path $bin 'dlss'
    $ambiente.LARP_STREAMLINE_DIR = Join-Path $bin 'streamline'
    $ambiente.LARP_S3_PLAN = Join-Path $raizNext 'resident.s3'
    $ambiente.LARP_S3_COST_EPOCH = $build.epoch
    $catalogado = $item.ambiente.Clone()
    $catalogado.LARP_CACHE_DIR = $item.LARP_CACHE_DIR
    if ((Hash-Ambiente $catalogado) -cne (Hash-Ambiente $ambiente)) { throw 'O ambiente de lançamento diverge do catálogo.' }
    # A escolha de mods e o perfil de save só valem para esta partida ou simulação.
    if ($simular -or $Modo -eq 'partida') {
        . (Join-Path $PSScriptRoot 'mods-next.ps1')
        Definir-ModsNext $ambiente (Join-Path $raizNext 'mods-trainer') $ModoMods
    }
    if ($isolado) {
        $dados = Join-Path $instanciaLauncher 'data-save-70pct'
        $ambiente.LARP_DATA_DIR = $dados
        $settings = Join-Path $dados '7952987A\settings.ini'
        $storage = Join-Path $dados '7952987A\storage'
        $saveEfetivo = Join-Path $dados '7952987A\saves'
        Write-Host 'Perfil de save: 70% (isolado)'
    } else {
        Write-Host 'Perfil de save: Meu save'
    }
    Confirmar-BibliotecasVideoNext $video $build $raizNext
    # O INI é a fonte dos controles de vídeo. Só parâmetros explícitos sobrescrevem.
    $planoEfetivo = $ambiente.Clone()
    foreach ($pair in $video.GetEnumerator()) { $planoEfetivo[$pair.Key] = $pair.Value }
    $ambiente = Montar-AmbienteVideoNext $ambiente $IntelXeFG $IntelXeSS.IsPresent
    $planoEfetivo.LARP_NEXT_INI = '1'
    $argumentos = @('run',$titulo,'--execute','--console',$consoleEfetivo)
    if ($pool -ne 'default') { $argumentos += @('--stream-budget',$pool) }
    if ($simular) {
        if ($isolado) { Preparar-Save70 $raizSant -Simular -Restaurar:$restaurar }
        $manifesto = Ler-Manifesto (Join-Path $cache 'pipelines\blobs\warm-manifest-v1.bin')
        $stamp = Join-Path $cache "preparado-$($build.epoch)"
        $cachePreparado = (Test-Path -LiteralPath $stamp -PathType Leaf) -and
            (Get-Content -LiteralPath $stamp -Raw).Trim() -ceq ($build.shaderCacheCommit ?? $build.commit) -and
            (Test-Path -LiteralPath (Join-Path $cache 'shaders') -PathType Container)
        Escrever-Etapa exe ok 'Executável e SHA-256 conferidos.'
        Escrever-Etapa abrir plano 'Ambiente, perfil de save e argumentos conferidos em modo seco.'
        [ordered]@{
            modoXeLL=[bool]$video.LARP_XESS_FG; frameWarpExperimental=($video.LARP_FRAME_WARP -eq 'on')
            console=$consoleEfetivo; streamBudget=$pool
            build=$item.commit; options=$planoEfetivo; launchOptions=$ambiente; play=@($exe) + $argumentos
            perfilSave=$PerfilSave; modoMods=$ModoMods; settings=$settings; save=$saveEfetivo; galeria=$storage
            cacheShadersPreparado=[bool]$cachePreparado; manifestoAnteriorEncontrado=[bool]$manifesto
        } | ConvertTo-Json -Depth 8
        exit 0
    }
    if ($Modo -eq 'preload') { throw 'Sant-VI Next reutiliza os shaders preparados e atualiza o manifesto ao jogar.' }
    if ($Modo -eq 'partida' -and $item.partidaLiberada -eq $false) { throw 'Partida retida no catálogo.' }
    if (Test-Path -LiteralPath $pausa) { throw 'A fila está pausada.' }

    $dono = "owner=lancador-sant-vi-next pid=$PID"
    Entrar-Trava $dono $false
    try {
        $pesados += 'MiniXS'
        Confirmar-PCDisponivel
        if ($isolado) {
            if ((Get-Content -LiteralPath $iniOrigem -Raw) -cne $iniTexto) { throw 'O INI de origem mudou durante o despacho.' }
            if ($restaurar) { Escrever-Etapa restaurar ativo 'Conferindo o modelo original.' }
            Preparar-Save70 $raizSant -Restaurar:$restaurar
            if ($Modo -in 'preparar-70pct','restaurar-70pct') {
                Escrever-Etapa restaurar ok 'Save de teste e configurações conferidos.'
                exit 0
            }
        }
        if ($Modo -eq 'backup') {
            if ($isolado) {
                $save = $dados
                $backups = Join-Path $instanciaLauncher 'backups-70pct'
            } else {
                $backups = Join-Path $instanciaLauncher 'backups'
            }
            Fazer-Backup -Prefixo 'sant-vi-next'
            exit 0
        }
        if ($Modo -ne 'partida') { throw 'Apenas o modo partida pode iniciar o runtime.' }
        if ($isolado -and ($ambiente.LARP_DATA_DIR -ine (Join-Path $instanciaLauncher 'data-save-70pct') -or
            $ambiente.LARP_CACHE_DIR -ine $cache)) { throw 'Diretório de teste ou de cache divergente.' }
        if ((Test-Path -LiteralPath $alerta) -or !(Test-Path -LiteralPath (Join-Path $evidencias 'validacao-liberada.json') -PathType Leaf)) {
            throw 'A vigia ou a validação do ambiente bloqueou a execução.'
        }
        if ((Hash-Arquivo $exe) -ine $item.sha256) { throw 'O executável mudou antes de jogar.' }
        if ((Get-Content -LiteralPath $settings -Raw) -cne $iniTexto -or
            ($isolado -and (Hash-Arquivo $iniOrigem) -cne (Hash-Arquivo $settings))) {
            throw 'O INI mudou durante o despacho. Tente novamente.'
        }
        $run = Join-Path $sessoes "sant-vi-next\$(Get-Date -Format yyyyMMdd-HHmmss-fff)-$PID"
        Confirmar-Caminho $run
        $null = [IO.Directory]::CreateDirectory($run)
        $plano = [pscustomobject]@{
            GaleriaIsolada=$isolado
            Exe=$exe; Argumentos=@('run', ('"' + $titulo + '"')) + $argumentos[2..($argumentos.Count-1)]
            Ambiente=$ambiente; DiretorioTrabalho=$diretorioPartida; Temporarios=$temporarios
        }
        Write-Host "Sessão: $run"
        $null = Executar-Passagem $plano $run $false ''
    } finally {
        Remover-MarcadorProprio $trava $dono
    }
    exit 0
} catch {
    [Console]::Error.WriteLine("Erro: $($_.Exception.Message)")
    exit 1
}
