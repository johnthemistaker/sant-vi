#Requires -Version 7.5
param(
    [switch]$Executar,
    [ValidatePattern('^[a-z0-9-]+$')][string]$Tag='warmup',
    [ValidateSet('A-original','profunda-ref','profunda-opt','profunda-politicas','profunda-churn','profunda-shadows','profunda-pool','profunda-rtfix','profunda-cpu','C-pso','D-vram','vodka-0.5.2','clancy-1.7.5')][string]$Braco='A-original',
    [switch]$Modelo70,
    [ValidateRange(10,180)][int]$MedirSegundos=30,
    [ValidateRange(1,600)][int]$PrepararMinutos=8,
    [ValidateRange(0,8)][int]$CaminharSegundos=0,
    [switch]$PsoSobDemanda,
    [switch]$SemFG,
    [switch]$Pso,
    [switch]$Trim,
    [switch]$Churn,
    [switch]$EsperarPso,
    [switch]$MedirGpu,
    [switch]$MedirMemoria,
    [switch]$FlagsRtDoTitulo,
    [ValidateRange(50,90)][int]$PoolTotalPct,
    [ValidateRange(8,256)][int]$TexBlockMiB,
    [ValidateRange(1,4096)][int]$ShadowHeadroomMiB
)
$ErrorActionPreference='Stop'
$lab='C:\Sant-VI-dev\vodka-20261210'
$orig="$lab\instancias\A-original"
$dry=& "$lab\partida-vodka.ps1" -Braco A-original -Perfil uso | ConvertFrom-Json
if($dry.executable_sha256 -cne '5D7F415B2933959000E3BB770FF28A224E29A722F0960BCFF1AC74A4D5738ED0'){throw 'Controle não é a Vodka original'}
$commit='7c48fd881afb6aaca5a5056d15de48be23c5f0e1'
$package=Join-Path "$lab/instancias" $Braco
$migracao = $Braco -in 'vodka-0.5.2','clancy-1.7.5'
$prefix = if($Braco -eq 'clancy-1.7.5'){'CLANCY'}else{'LARP'}
if($migracao){
    if(!$Modelo70){throw 'O A/B de migração usa o save de 70%'}
    $fg=if($SemFG){'off'}else{'2x'}
    $dry=& "$PSScriptRoot/../../migracao-052/plano-ab.ps1" -Braco $Braco -FG $fg | ConvertFrom-Json
    $package=Split-Path -Parent (Split-Path -Parent $dry.binary)
    $commit=$dry.source_commit
}
elseif($Braco -ne 'A-original'){
    $provenance=Get-Content -LiteralPath "$package/origem.json" -Raw | ConvertFrom-Json
    $dry.binary=Join-Path $package 'bin/vodka.exe'
    $dry.executable_sha256=$provenance.exe_sha256
    if((Get-FileHash -LiteralPath $dry.binary).Hash -cne $dry.executable_sha256){throw 'Hash do braço privado divergiu'}
    $commit=$provenance.benchmark_commit
    if(!$commit){$commit=$provenance.optimization_commit}
    if(!$commit){$commit=$provenance.vram_commit}
    $dry.arm=$Braco
    foreach($key in 'LARP_SHADER_REPLACE','LARP_DLSS_PATH','LARP_FSR_PATH','LARP_STREAMLINE_DIR'){
        $dry.environment.$key=Join-Path "$package/bin" (Split-Path -Leaf $dry.environment.$key)
    }
    if($Braco -in 'profunda-ref','profunda-opt','profunda-politicas','profunda-churn','profunda-shadows','profunda-pool','profunda-rtfix','profunda-cpu'){
        $dry.environment | Add-Member -NotePropertyName LARP_TITLE_PRESENT_RAW -NotePropertyValue '1'
    }
}
if($Pso){$dry.environment | Add-Member -NotePropertyName LARP_PSO_RETAIN_SLOW -NotePropertyValue '1'}
if($Trim){$dry.environment | Add-Member -NotePropertyName LARP_TEXHEAP_TRIM_EMPTY -NotePropertyValue '1'}
if($Churn){
    if($Braco -notin 'profunda-churn','profunda-shadows','profunda-pool','profunda-rtfix'){throw 'Use o binário privado da sonda de churn'}
    $dry.environment | Add-Member -NotePropertyName LARP_MEM_LOG -NotePropertyValue '1'
    $dry.environment | Add-Member -NotePropertyName LARP_MIP_CHURN -NotePropertyValue '1'
}
if($SemFG -and !$migracao){
    $dry.environment.LARP_FRAME_GENERATION='off'
    $dry.profile='controle-K-FG-off-wait'
}
if(($SemFG -or $EsperarPso) -and !$migracao){
    $dry.environment | Add-Member -NotePropertyName LARP_WAIT_PIPELINES -NotePropertyValue '1'
}
if($MedirGpu -and !$migracao){$dry.environment | Add-Member -NotePropertyName LARP_CARD_TIMES -NotePropertyValue '1'}
if($MedirMemoria -and !$migracao){$dry.environment | Add-Member -NotePropertyName LARP_MEM_LOG -NotePropertyValue '1'}
if($PsoSobDemanda){
    if($Braco -ne 'vodka-0.5.2'){throw 'Modo sob demanda verificado apenas na Vodka 0.5.2'}
    $dry.environment | Add-Member -NotePropertyName LARP_LAZY_PIPELINES -NotePropertyValue '1'
}
if($FlagsRtDoTitulo){$dry.environment | Add-Member -NotePropertyName LARP_RT_FAST_TRACE -NotePropertyValue '0'}
if($PSBoundParameters.ContainsKey('PoolTotalPct')){
    if($Braco -ne 'profunda-pool'){throw 'Use o binário privado da política de pool total'}
    $dry.environment | Add-Member -NotePropertyName LARP_STREAM_TOTAL_DXGI_PCT -NotePropertyValue ([string]$PoolTotalPct)
}
if($PSBoundParameters.ContainsKey('TexBlockMiB')){
    $dry.environment | Add-Member -NotePropertyName LARP_TEX_BLOCK_MB -NotePropertyValue ([string]$TexBlockMiB)
}
if($PSBoundParameters.ContainsKey('ShadowHeadroomMiB')){
    if($Braco -ne 'profunda-shadows'){throw 'Use o binário privado da política de cópias'}
    $dry.environment | Add-Member -NotePropertyName LARP_SHADOW_HEADROOM_MB -NotePropertyValue ([string]$ShadowHeadroomMiB)
}
if(!$Executar){$dry | ConvertTo-Json -Depth 5; return}
if((Get-Process -Id $PID).SessionId -eq 0){throw 'Sessão não interativa'}
$principal=[Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
if($principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){throw 'Execute como usuário normal para não gravar perfil NVIDIA'}
. 'C:/Users/joaop/Projetos/Lancador/procedimento.ps1'
. 'C:/Users/joaop/Projetos/Lancador/save-isolado.ps1'
Confirmar-PCDisponivel
if((Test-Path -LiteralPath $pausa) -or (Test-Path -LiteralPath $alerta)){throw 'Fila pausada ou vigia do título ativa'}
if(!('RodadaReproduzida' -as [type])){Add-Type -Path 'C:/ReC-relatorios/_work/orq/RodadaReproduzida.cs'}
$run=Join-Path "$lab\profunda-capturas" ("{0}-{1}" -f (Get-Date -Format 'yyyyMMdd-HHmmss-fff'),$Tag)
Confirmar-Caminho $run
[void][IO.Directory]::CreateDirectory($run)
$data=Join-Path $run 'data'
$slot="$orig\data\7952987A"
$seed=if($Modelo70){'C:\Users\joaop\Projetos\Sant-VI\laboratorio\Larp-agua\data-modelo-70pct\7952987A'}else{$slot}
Copiar-DadosPartidaIsolada $data "$seed\saves" "$seed\storage" "$slot\settings.ini"
$temp=Join-Path $run 'temp'
[void][IO.Directory]::CreateDirectory($temp)
$dry.environment."${prefix}_DATA_DIR"=$data
$dry.environment.TEMP=$temp
$dry.environment.TMP=$temp
$presentmon='C:\Users\joaop\Projetos\Sant-VI\NG\ferramentas-c2\presentmon\PresentMon-2.6.1-x64.exe'
function Mark($label){('{0:o} {1}' -f [datetime]::Now,$label)|Add-Content -LiteralPath "$run/marcos.log"}
function Fingerprint-Cache($path){
    $inv=Get-ChildItem -LiteralPath $path -Recurse -File | Sort-Object FullName | ForEach-Object {
        '{0}|{1}|{2}' -f [IO.Path]::GetRelativePath($path,$_.FullName),$_.Length,$_.LastWriteTimeUtc.Ticks
    }
    [pscustomobject]@{files=$inv.Count;inventory_sha256=Hash-Texto ($inv -join [Environment]::NewLine)}
}
function Tap-Enter($process){
    $process.Refresh()
    if($process.MainWindowHandle -eq [IntPtr]::Zero){return $false}
    $ev=@([RodadaReproduzida+KeyEvent]::new(0,0x1c,$false),[RodadaReproduzida+KeyEvent]::new(180,0x1c,$true))
    $until=[Diagnostics.Stopwatch]::GetTimestamp()+[Diagnostics.Stopwatch]::Frequency*5
    $r=[RodadaReproduzida]::Play($process.MainWindowHandle,$process.Id,$ev,[datetime]::UtcNow,$until)
    if($r.Error){
        Mark "Enter não concluído na janela privada: $($r.Error)"
        return $false
    }
    Mark 'Enter enviado à janela privada'
    return $true
}
function Walk-Forward($process,[int]$duration){
    $process.Refresh()
    $h=$process.MainWindowHandle
    if(![RodadaReproduzida]::IsForegroundWindow($h,$process.Id)){throw 'Foco ausente antes do trecho de movimento'}
    $ms=$duration*1000
    $events=@([RodadaReproduzida+KeyEvent]::new(0,0x11,$false),[RodadaReproduzida+KeyEvent]::new($ms,0x11,$true))
    $until=[Diagnostics.Stopwatch]::GetTimestamp()+[Diagnostics.Stopwatch]::Frequency*($duration+5)
    Mark "trecho de movimento iniciou (W por ${duration}s)"
    $result=[RodadaReproduzida]::Play($h,$process.Id,$events,[datetime]::UtcNow,$until)
    if($result.Error){throw "Trecho de movimento não concluído: $($result.Error)"}
    Mark 'trecho de movimento concluído'
}
if((Get-Content -LiteralPath $trava -Raw) -notmatch "(?m)^pid=$PID\s*$"){throw 'Execute pela fila pesada local'}
$process=$pm=$stdout=$stderr=$null
$copies=@()
try{
    Confirmar-PCDisponivel
    $movement=if($CaminharSegundos){"; trecho W de ${CaminharSegundos}s no início da amostra"}else{'; câmera parada'}
    $dry|Add-Member -NotePropertyName replay -NotePropertyValue "Enter após fila de pipelines; amostra de $MedirSegundos s após três resumos estáveis de pelo menos 5000 draws$movement"
    $dry|Add-Member -NotePropertyName cache_before -NotePropertyValue (Fingerprint-Cache $dry.environment."${prefix}_CACHE_DIR")
    $dry|Add-Member -NotePropertyName source_commit -NotePropertyValue $commit -Force
    $dry|Add-Member -NotePropertyName data_seed -NotePropertyValue $seed
    $dry|Add-Member -NotePropertyName data_hashes -NotePropertyValue @(
        Get-ChildItem -LiteralPath $data -File -Recurse | Get-FileHash | Select-Object Path,Hash
    )
    $dry|Add-Member -NotePropertyName presentmon_sha256 -NotePropertyValue (Hash-Arquivo $presentmon)
    $dry|ConvertTo-Json -Depth 6|Set-Content -LiteralPath "$run/config.json" -Encoding utf8
    $s=[Diagnostics.ProcessStartInfo]::new($dry.binary)
    $s.WorkingDirectory=$package
    $s.UseShellExecute=$false
    $s.RedirectStandardOutput=$true;$s.RedirectStandardError=$true
    foreach($k in @($s.Environment.Keys)){if($k -match '^(LARP_|VKD3D_|CLANCY_|DARNER_)'){[void]$s.Environment.Remove($k)}}
    foreach($p in $dry.environment.PSObject.Properties){$s.Environment[$p.Name]=[string]$p.Value}
    foreach($x in $dry.args){$s.ArgumentList.Add($x)}
    $stdout=[IO.FileStream]::new("$run/play.log",'CreateNew','Write','Read',1)
    $stderr=[IO.FileStream]::new("$run/play.err",'CreateNew','Write','Read',1)
    $process=[Diagnostics.Process]::Start($s)
    $copies=@($process.StandardOutput.BaseStream.CopyToAsync($stdout),$process.StandardError.BaseStream.CopyToAsync($stderr))
    Mark "boot pid=$($process.Id)"
    $lastEnter=[datetime]::MinValue;$presses=0;$ready=$false;$dense=$false
    $maxPresses=if($Modelo70){2}else{4}
    $until=[datetime]::UtcNow.AddMinutes($PrepararMinutos)
    while([datetime]::UtcNow -lt $until -and !$process.HasExited){
        $plain=(Get-Content -LiteralPath "$run/play.err" -Tail 250 -ErrorAction SilentlyContinue) -replace '\x1b\[[0-?]*[ -/]*[@-~]',''
        if(!$ready -and ($plain -match 'the title gets its input|pipelines: all made')){
            $ready=$true
            Mark 'input liberado'
        }
        $renders=@($plain|Select-String -Pattern '(\d+) draws/frame; dropped per frame: (\d+)')
        $draws=@($renders|ForEach-Object{[int]$_.Matches[0].Groups[1].Value})
        if(!$ready -and $PsoSobDemanda -and $draws.Count -ge 2){
            $ready=$true
            Mark 'menu em execução; PSOs sob demanda'
        }
        $drops=@($renders|Select-Object -Last 3|ForEach-Object{[int]$_.Matches[0].Groups[2].Value})
        $stable=$draws.Count -ge 3 -and $draws[-1] -ge 5000 -and $draws[-2] -ge 5000 -and $draws[-3] -ge 5000 -and
            [Math]::Max($draws[-1],[Math]::Max($draws[-2],$draws[-3])) -le 1.25*[Math]::Min($draws[-1],[Math]::Min($draws[-2],$draws[-3])) -and
            ($drops | Measure-Object -Sum).Sum -eq 0
        if($stable){
            Mark "mundo denso ($($draws[-3]),$($draws[-2]),$($draws[-1]) draws)"
            $dense=$true
            break
        }
        if($ready -and $presses -lt $maxPresses -and $draws.Count -ge 2 -and $draws[-1] -lt 100 -and $draws[-2] -lt 100 -and
           ([datetime]::UtcNow-$lastEnter).TotalSeconds -ge 22){
            if(Tap-Enter $process){$presses++}
            $lastEnter=[datetime]::UtcNow
        }
        Start-Sleep -Milliseconds 750
    }
    if($process.HasExited){throw "Runtime encerrou na preparação ($($process.ExitCode))"}
    if(!$dense){throw 'Limite de espera do mundo denso'}
    $process.Refresh()
    if(![RodadaReproduzida]::IsForegroundWindow($process.MainWindowHandle,$process.Id)){throw 'Foco do jogo ausente'}
    try { & "$PSScriptRoot/capturar-janela.ps1" -Process $process -Path "$run/camera.png" -ComposicaoDesktop:$migracao }
    catch { Mark "captura de imagem indisponível: $($_.Exception.Message)" }
    if($dry.environment.LARP_TITLE_PRESENT_RAW -eq '1'){
        Mark 'amostra nativa do título iniciou'
        $start=[Diagnostics.Stopwatch]::StartNew()
        if($CaminharSegundos){Walk-Forward $process $CaminharSegundos}
        while($start.Elapsed.TotalSeconds -lt $MedirSegundos){
            if($process.HasExited){throw 'Jogo encerrou durante a amostra'}
            $process.Refresh()
            if(![RodadaReproduzida]::IsForegroundWindow($process.MainWindowHandle,$process.Id)){throw 'Foco mudou durante a amostra'}
            Start-Sleep -Milliseconds 250
        }
        Mark 'amostra nativa do título concluída'
        try { & "$PSScriptRoot/capturar-janela.ps1" -Process $process -Path "$run/camera-fim.png" -ComposicaoDesktop:$migracao }
        catch { Mark "imagem final indisponível: $($_.Exception.Message)" }
        Write-Output $run
        return
    }
    $mon=[Diagnostics.ProcessStartInfo]::new($presentmon)
    $mon.UseShellExecute=$false;$mon.CreateNoWindow=$true
    $mon.RedirectStandardError=$true;$mon.RedirectStandardOutput=$true
    foreach($x in @('--process_id',[string]$process.Id,'--session_name',"VodkaProfunda$($process.Id)",
        '--timed',[string]$MedirSegundos,'--terminate_after_timed','--terminate_on_proc_exit','--no_console_stats',
        '--track_frame_type','--date_time','--output_file',"$run/presents.csv")){$mon.ArgumentList.Add($x)}
    $pm=[Diagnostics.Process]::Start($mon)
    $mo=$pm.StandardOutput.ReadToEndAsync();$me=$pm.StandardError.ReadToEndAsync()
    Mark "ETW iniciado; monitor=$($pm.Id)"
    $sampleStart=[datetime]::UtcNow
    $finish=$sampleStart.AddSeconds($MedirSegundos+15)
    $sampleEnd=$sampleStart.AddSeconds($MedirSegundos)
    if($CaminharSegundos){Walk-Forward $process $CaminharSegundos}
    while([datetime]::UtcNow -lt $finish -and (!$pm.HasExited -or [datetime]::UtcNow -lt $sampleEnd)){
        if($process.HasExited){throw 'Jogo encerrou durante a amostra'}
        if(![RodadaReproduzida]::IsForegroundWindow($process.MainWindowHandle,$process.Id)){throw 'Foco mudou durante a amostra'}
        Start-Sleep -Milliseconds 250
    }
    if(!$pm.HasExited){throw 'PresentMon não encerrou no prazo'}
    $mo.Result|Set-Content -LiteralPath "$run/presentmon.log"
    $me.Result|Set-Content -LiteralPath "$run/presentmon.err"
    if($pm.ExitCode -or !(Test-Path -LiteralPath "$run/presents.csv")){
        Mark "ETW sem intervalos individuais (código $($pm.ExitCode)); mantidos só os resumos do título"
    } else {
        Mark 'ETW concluído'
    }
    try { & "$PSScriptRoot/capturar-janela.ps1" -Process $process -Path "$run/camera-fim.png" -ComposicaoDesktop:$migracao }
    catch { Mark "imagem final indisponível: $($_.Exception.Message)" }
}catch{
    Mark "rodada inválida: $($_.Exception.Message)"
    throw
}finally{
    try{
        if($pm -and !$pm.HasExited){$pm.Kill();$pm.WaitForExit()}
        if($process -and !$process.HasExited){
            Mark 'solicitado encerramento da instância privada'
            [void]$process.CloseMainWindow()
            if(!$process.WaitForExit(20000)){
                Mark 'encerramento forçado da instância privada'
                $process.Kill();$process.WaitForExit()
            }
        }
        if($copies.Count){[Threading.Tasks.Task]::WaitAll([Threading.Tasks.Task[]]$copies)}
        if($stdout){$stdout.Dispose()}
        if($stderr){$stderr.Dispose()}
        if($process -and $process.HasExited){Mark "runtime exit_code=$($process.ExitCode)"}
        Fingerprint-Cache $dry.environment."${prefix}_CACHE_DIR"|ConvertTo-Json|Set-Content -LiteralPath "$run/cache-depois.json"
    }finally{}
}
Write-Output $run

