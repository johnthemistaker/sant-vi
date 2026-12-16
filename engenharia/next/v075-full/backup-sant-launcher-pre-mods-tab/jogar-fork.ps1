#Requires -Version 7.5
[CmdletBinding(DefaultParameterSetName='Versao')]
param(
    [Parameter(Mandatory, ParameterSetName='Versao')][string]$Versao,
    [Parameter(Mandatory, ParameterSetName='Config')][string]$Config,
    [ValidateSet('seco','preload','partida','backup')][string]$Modo = 'seco',
    [ValidateSet('','series-x','series-s')][string]$Console = '',
    [ValidateRange(2,4)][int]$IntelXeFG,
    [switch]$IntelXeSS,
    [ValidateSet('anr')][string]$FgNativo,
    [ValidateSet('atual','70')][string]$SaveIsolado,
    [switch]$Seco
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'procedimento.ps1')
. (Join-Path $PSScriptRoot 'fork-compatibilidade.ps1')
. (Join-Path $PSScriptRoot 'intel-xefg.ps1')
. (Join-Path $PSScriptRoot 'anr-local.ps1')

try {
    $item = if ($PSCmdlet.ParameterSetName -eq 'Config') {
        $configPath = [IO.Path]::GetFullPath($Config)
        Ler-Catalogo | Where-Object { $_.forks -and $_.configCandidata -ieq $configPath }
    } else {
        Ler-Catalogo | Where-Object { $_.forks -and $_.id -ceq $Versao }
    }
    if (!$item) { throw 'Fork ausente do catálogo.' }
    $fork = $item.forks
    $projetos = Split-Path $PSScriptRoot
    $raizForks = Join-Path $projetos 'Sant-VI\forks'
    $pasta = [IO.Path]::GetFullPath($fork.instancia)
    if ([IO.Path]::GetDirectoryName($pasta) -ine $raizForks -or $fork.prefixo -cnotmatch '^[A-Z][A-Z0-9_]*$' -or
        $fork.binario -cnotmatch '^[a-z0-9][a-z0-9_-]*\.exe$') { throw 'Instância ou protocolo inválido no catálogo.' }
    $bin = Join-Path $pasta 'bin'
    $exe = Join-Path $bin $fork.binario
    $dados = Join-Path $pasta 'data'
    $cache = Join-Path $pasta 'cache'
    $pipelines = Join-Path $cache 'pipelines'
    $temporarios = Join-Path $pasta 'temp'
    $jogo = Join-Path $projetos 'Sant-VI\gta-6\GTA6.Xbox.v1.0.2.1'
    $titulo = Join-Path $jogo 'game_scarlett_master.exe'
    $iniFork = Join-Path $dados '7952987A\settings.ini'
    foreach ($caminho in $exe,$iniFork,$pipelines,$temporarios,$titulo) { Confirmar-Caminho $caminho }
    Confirmar-Caminho $dados
    Confirmar-Arvore $dados (Join-Path $dados '7952987A\saves')
    foreach ($local in $bin,$cache) { Confirmar-Caminho $local; Confirmar-Arvore $local }
    if ($exe -ine $item.exe -or (Hash-Arquivo $exe) -ine $item.sha256) { throw 'Executável ou SHA-256 divergente.' }
    if (!(Test-Path -LiteralPath $titulo -PathType Leaf) -or !(Test-Path -LiteralPath $iniFork -PathType Leaf)) {
        throw 'Título ou settings.ini do fork ausente.'
    }
    Escrever-Etapa exe ok 'SHA-256 do executável do fork conferido.'
    if (!$Console) { $Console = $item.console }
    if ($Console -notin 'series-x','series-s') { throw 'Console inválido no catálogo.' }
    $aquecimento = $Modo -eq 'preload'
    if ($aquecimento -and !$fork.preload) { throw 'Este fork não declara suporte a preload.' }
    $prefixo = $fork.prefixo
    $ambiente = [ordered]@{
        "$($prefixo)_GAME_DIR" = $jogo
        "$($prefixo)_DATA_DIR" = $dados
        "$($prefixo)_CACHE_DIR" = $cache
        "$($prefixo)_SHADER_REPLACE" = Join-Path $bin 'shader-replace'
        "$($prefixo)_DLSS_PATH" = Join-Path $bin 'dlss'
        "$($prefixo)_FSR_PATH" = Join-Path $bin 'fsr'
        TEMP = $temporarios
        TMP = $temporarios
    }
    if ($fork.dlssPreset) {
        if ($fork.dlssPreset -cnotmatch '^[A-O]$') { throw 'Predefinição DLSS inválida no catálogo.' }
        $ambiente["${prefixo}_DLSS_PRESET"] = $fork.dlssPreset
    }
    if ($fork.pipelinesSobDemanda -and $Modo -in 'partida','seco') {
        switch ($fork.repo) {
            'skuza-oss/vodka' {
                $ambiente['LARP_LAZY_PIPELINES'] = '1'
                $ambiente['LARP_WAIT_PIPELINES'] = '1'
            }
            'ka1qux/clancy-larp' { $ambiente['CLANCY_PIPELINE_HOLD'] = 'drawn' }
        }
    }
    $receitaXeFG = $null
    $shaExecucao = $item.sha256
    if ($FgNativo -and $IntelXeSS) { throw 'Selecione outro gerador para usar XeSS-SR nesta versão.' }
    if ($FgNativo -and $item.id -cin 'fork-vodka-v0-4-8','larpcity-v1-3-0') {
        if ($IntelXeFG -or $Modo -eq 'backup' -or $Console -ne 'series-x') {
            throw 'ANR local exige Series X para preparar ou executar o runtime.'
        }
        $receitaAnr = Resolver-AnrLocal $item
        $exe = $receitaAnr.Exe
        $shaExecucao = $receitaAnr.SHA
        foreach ($variavel in $receitaAnr.Ambiente.GetEnumerator()) { $ambiente[$variavel.Key] = $variavel.Value }
        Escrever-Etapa exe ok 'Variante local, dependências e DLL da Apex conferidas. ANR 2× solicitado.'
    } elseif ($FgNativo) {
        $local = $fork.anrLocal
        if ($IntelXeFG -or $Modo -eq 'backup' -or $fork.repo -cne 'ka1qux/clancy-larp' -or
            !$local -or $local.baseCommit -cne $item.commit -or $local.baseSha256 -ine $item.sha256 -or
            $local.binario -cne 'clancy-anr.exe') { throw 'ANR sem variante verificada para a release selecionada.' }
        $exe = Join-Path $bin $local.binario
        $dllApex = Join-Path $PSScriptRoot 'sdk\apex\FG-V.B20\dlssg\nvngx_dlssg.dll'
        foreach ($arquivo in $exe,$dllApex) { Confirmar-Caminho $arquivo }
        if ((Hash-Arquivo $exe) -ine $local.sha256 -or (Hash-Arquivo $dllApex) -ine $local.dllSha256) {
            throw 'Executável ANR ou DLL da Apex divergente da variante registrada.'
        }
        $shaExecucao = $local.sha256
        $ambiente['CLANCY_FG_BACKEND'] = 'anr'
        $ambiente['CLANCY_FRAME_GENERATOR'] = 'dlss'
        $ambiente['CLANCY_ANR_PATH'] = $dllApex
        Escrever-Etapa exe ok 'Variante local e DLL da Apex conferidas. ANR solicitado.'
    }
    if ($IntelXeFG -or $IntelXeSS) {
        if ($Modo -notin 'partida','seco') { throw 'Intel XeSS exige partida ou modo seco.' }
        $receitaXeFG = Resolver-IntelXe $item $IntelXeFG ([bool]$IntelXeSS)
        $exe = $receitaXeFG.Exe
        $shaExecucao = $receitaXeFG.SHA
        foreach ($variavel in $receitaXeFG.Ambiente.GetEnumerator()) { $ambiente[$variavel.Key] = $variavel.Value }
        Escrever-Etapa exe ok 'SDK Intel XeSS e executável conferidos.'
    }
    if ($SaveIsolado) {
        if ($Modo -notin 'partida','seco' -or $FgNativo) { throw 'Modo incompatível com a partida isolada.' }
        . (Join-Path $PSScriptRoot 'save-isolado.ps1')
        $privado = Join-Path $PSScriptRoot ("partidas-isoladas/{0}-{1}-{2}/data" -f (Get-Date -Format 'yyyyMMdd-HHmmss'),$SaveIsolado,[guid]::NewGuid().ToString('N'))
        $ambiente["${prefixo}_DATA_DIR"] = $privado
        $origemSlot = if ($SaveIsolado -eq '70') {
            Join-Path $projetos 'Sant-VI/laboratorio/Larp-agua/data-modelo-70pct/7952987A/saves'
        } else { $saveComum }
        $origemStorage = Join-Path (Split-Path $origemSlot) 'storage'
    }
    $resolucao = $null
    if ($fork.resolucaoPorEnv -and $Modo -ne 'backup') {
        $aceitas = @($fork.resolucoes)
        if (!$fork.resolucaoPadrao -or $fork.resolucaoPadrao -cnotin $aceitas -or
            @($aceitas | Where-Object { $_ -cnotmatch '^[1-9][0-9]{2,4}x[1-9][0-9]{2,4}$' }).Count) {
            throw 'Resoluções de lançamento inválidas no catálogo do fork.'
        }
        $resolucao = $fork.resolucaoPadrao
        foreach ($linha in Get-Content -LiteralPath $iniFork) {
            if ($linha -notmatch '^\s*resolution\s*=\s*([^;#]+)') { continue }
            $valor = $Matches[1].Trim().ToLowerInvariant()
            $valor = switch ($valor) {
                { $_ -in '4k','2160p' } { '3840x2160' }
                '1440p' { '2560x1440' }
                '1080p' { '1920x1080' }
                '936p' { '1664x936' }
                '720p' { '1280x720' }
                default { $valor }
            }
            if ($valor -in 'default','5120x1440','3440x1440' -or $valor -cin $aceitas) {
                $resolucao = if ($valor -cin $aceitas) { $valor } else { $fork.resolucaoPadrao }
            }
        }
        if (!$aquecimento -or !$fork.preloadOffline) { $ambiente["$($prefixo)_RESOLUTION"] = $resolucao }
    }
    foreach ($linha in Get-Content -LiteralPath $iniFork) {
        if ($linha -match '^\s*(cache_dir|data_dir|shader_replace|pipeline_cache_dir)\s*=\s*([^;#]+)' -and
            $Matches[2].Trim() -notin '', 'default' -and
            ($Matches[1] -ne 'pipeline_cache_dir' -or !($fork.pipelineCacheEnv ?? $true))) {
            throw 'O INI do fork contém um caminho personalizado fora do procedimento de isolamento.'
        }
    }
    if ($fork.pipelineCacheEnv ?? $true) { $ambiente["$($prefixo)_PIPELINE_CACHE_DIR"] = $pipelines }
    if ($fork.preload -and !$fork.preloadOffline) {
        $ambiente["$($prefixo)_PRELOAD"] = if ($aquecimento) {'1'} else {'0'}
    }
    $manifestosFg = $null
    if (($FgNativo -or $receitaXeFG) -and !$fork.preloadOffline) {
        $variaveisIdentidade = @{}
        foreach ($nome in $ambiente.Keys) {
            if ($nome -notin 'TEMP','TMP',"${prefixo}_PRELOAD","${prefixo}_LOG") {
                $variaveisIdentidade[$nome] = $ambiente[$nome]
            }
        }
        $chaveFg = "$shaExecucao-$Console-$(Hash-Ambiente $variaveisIdentidade)"
        $storeFg = Join-Path $pasta 'manifestos\fg'
        $manifestosFg = Novo-PlanoManifestosFg $cache $storeFg $chaveFg
    }
    if ($aquecimento -and $fork.preloadOffline) {
        $argumentos = @('prepare-shaders', $jogo, '--pipelines')
    } else {
        $argumentos = @('run', $titulo, '--execute', '--console', $Console)
        $budget = [string]$item.streamBudget
        if ($budget -ne 'default') {
            if ($budget -notmatch '^\d{1,7}$' -or [int]$budget -lt 1 -or [int]$budget -gt 1048576) { throw 'Orçamento inválido.' }
            $argumentos += '--stream-budget', $budget
        }
    }
    if ($Seco -or $Modo -eq 'seco') {
        $comando = ('"{0}" {1} "{2}" ' -f $exe, $argumentos[0], $argumentos[1]) +
            ($argumentos[2..($argumentos.Count-1)] -join ' ')
        Write-Host "Comando: $comando"
        Write-Host "Diretório de trabalho: $pasta"
        Write-Host "Configuração: $iniFork"
        if ($resolucao) {
            $origemResolucao = if ($aquecimento -and $fork.preloadOffline) { 'preparo offline independente da resolução' }
                else { "$($prefixo)_RESOLUTION no boot" }
            Write-Host "Resolução de partida: $resolucao ($origemResolucao)"
        }
        foreach ($variavel in $ambiente.GetEnumerator()) { Write-Host "$($variavel.Key)=$($variavel.Value)" }
        if ($manifestosFg) { Write-Host "Armazém FG: $storeFg | identidade do lançador: $chaveFg" }
        Escrever-Etapa abrir plano 'Comando do fork conferido em modo seco.'
        exit 0
    }
    if ($Modo -eq 'partida' -and $item.partidaLiberada -eq $false) { throw 'Partida retida no catálogo.' }
    if (Test-Path -LiteralPath $pausa) { throw 'A fila está pausada.' }
    $dono = "owner=fork-$($item.id) pid=$PID"
    Entrar-Trava $dono $false
    $manterTrava = $false
    try {
        if ($aquecimento) { Confirmar-EspacoLivre $cache 3GB }
        if ($receitaXeFG) { $null = Resolver-IntelXe $item $IntelXeFG ([bool]$IntelXeSS) }
        $pesados += [IO.Path]::GetFileNameWithoutExtension($exe)
        Confirmar-PCDisponivel
        if (Test-Path -LiteralPath $pausa) { throw 'A fila está pausada.' }
        if ($SaveIsolado) {
            Copiar-DadosPartidaIsolada $privado $origemSlot $origemStorage $iniFork
        } else { Vincular-SaveComum $dados }
        if ($Modo -eq 'backup') {
            $pastaBackup = Join-Path $pasta 'backups'
            Confirmar-Caminho $pastaBackup
            $null = [IO.Directory]::CreateDirectory($pastaBackup)
            $destino = Join-Path $pastaBackup ("data-{0}-{1}" -f (Get-Date -Format 'yyyyMMdd-HHmmss-fff'), $PID)
            Copy-Item -LiteralPath $dados -Destination $destino -Recurse
            Escrever-Etapa backup ok "Backup dos dados do fork: $destino"
            exit 0
        }
        if ((Test-Path -LiteralPath $alerta) -or !(Test-Path -LiteralPath (Join-Path $evidencias 'validacao-liberada.json'))) {
            throw 'A vigia ou a validação do ambiente bloqueou a execução.'
        }
        if ((Hash-Arquivo $exe) -ine $shaExecucao) { throw 'O executável mudou antes da execução.' }
        $null = [IO.Directory]::CreateDirectory($temporarios)
        $inicio = [Diagnostics.ProcessStartInfo]::new($exe)
        $inicio.WorkingDirectory = $pasta
        $inicio.UseShellExecute = $false
        $inicio.CreateNoWindow = $true
        $pendenteCache = Join-Path $cache 'preload-validar.sha256'
        Confirmar-Caminho $pendenteCache
        $observarCache = !$FgNativo -and !$IntelXeFG -and (Test-Path -LiteralPath $pendenteCache -PathType Leaf) -and
            (Get-Content -LiteralPath $pendenteCache -Raw).Trim() -ceq $item.sha256
        $observarRuntime = $observarCache -or [bool]$FgNativo -or [bool]$receitaXeFG
        $inicio.RedirectStandardOutput = $observarRuntime
        $inicio.RedirectStandardError = $observarRuntime
        foreach ($nome in @($inicio.Environment.Keys)) {
            if ($nome -match ('^(LARP_|CLANCY_|DARNER_|VKD3D_|' + [regex]::Escape($prefixo) + '_)')) {
                $null = $inicio.Environment.Remove($nome)
            }
        }
        foreach ($variavel in $ambiente.GetEnumerator()) { $inicio.Environment[$variavel.Key] = $variavel.Value }
        if ($FgNativo -or $IntelXeFG) { $inicio.Environment["$($prefixo)_LOG"] = "info" }
        if ($observarCache) { $inicio.Environment["$($prefixo)_LOG"] = 'info,larp_gpu::queue=debug,clancy_gpu::queue=debug' }
        foreach ($argumento in $argumentos) { $inicio.ArgumentList.Add($argumento) }
        Escrever-Etapa abrir ativo 'Iniciando o runtime do fork.'
        if ($manifestosFg) { Abrir-ManifestosFg $manifestosFg }
        if (!$aquecimento -and !$SaveIsolado) { Sincronizar-Galeria }
        $processo = [Diagnostics.Process]::Start($inicio)
        try {
            Escrever-Etapa abrir ok 'Runtime do fork iniciado.'
            Escrever-Etapa jogar ativo $(if ($aquecimento) {'Aquecimento em andamento.'} else {'Partida em andamento.'})
            $medicao = if ($observarRuntime) { Observar-CacheFork $processo -Anr:([bool]$FgNativo) -XeFG:([bool]$IntelXeFG) }
            $processo.WaitForExit()
            if (!$aquecimento -and !$SaveIsolado) { Sincronizar-Galeria }
            if ($observarCache) { Registrar-ValidacaoCacheFork $cache $item $Modo $medicao }
            if ($processo.ExitCode -ne 0) { throw "O runtime do fork terminou com código $($processo.ExitCode)." }
            if ($manifestosFg) {
                $gravouManifesto = Guardar-ManifestosFg $manifestosFg
                if ($aquecimento -and !$gravouManifesto -and !$medicao.ManifestoCarregado) {
                    throw 'O runtime encerrou sem gerar ou confirmar o manifesto da variante FG.'
                }
            }
            if ($aquecimento -and !$FgNativo) {
                $registroAquecimento = Join-Path $cache 'preload-concluido.sha256'
                Confirmar-Caminho $registroAquecimento
                $temporarioRegistro = "$registroAquecimento.$PID.tmp"
                try {
                    [IO.File]::WriteAllText($temporarioRegistro, [string]$item.sha256)
                    [IO.File]::Move($temporarioRegistro, $registroAquecimento, $true)
                } finally { [IO.File]::Delete($temporarioRegistro) }
                $avisoCache = Join-Path $cache 'preload-divergencia.txt'
                Confirmar-Caminho $avisoCache
                [IO.File]::Delete($avisoCache)
            }
            Escrever-Etapa jogar ok $(if ($medicao.XeFGStatus) { $medicao.XeFGStatus } elseif ($medicao.AnrStatus) { $medicao.AnrStatus } else { 'Runtime do fork encerrado.' })
        } finally {
            try { $processo.WaitForExit() } finally { $processo.Dispose() }
        }
    } finally {
        try {
            if ($manifestosFg) {
                $manterTrava = $true
                Restaurar-ManifestosFg $manifestosFg
                $manterTrava = $false
            }
        } finally {
            if (!$manterTrava) { Remover-MarcadorProprio $trava $dono }
        }
    }
} catch {
    [Console]::Error.WriteLine("Erro: $($_.Exception.Message)")
    exit 1
}
