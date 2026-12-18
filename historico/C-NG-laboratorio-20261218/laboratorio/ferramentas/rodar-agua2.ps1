# Rodada autônoma da investigação da borda da água (instância isolada CNF-v1.2.3-agua).
# Abre o larp como o launch.ps1 oficial (mesmo ambiente), com variáveis extras, roteiro de
# controle, capturas sob demanda (arquivo `now`) e print da janela em resolução cheia.
# Só roda com a fila livre: sem pausa do João, sem trava pesada e sem outro larp aberto.
# Fecha o jogo pelo SC_CLOSE (saída da própria CNF, que grava o cache).
param(
    [Parameter(Mandatory)] [string]$Rotulo,
    [string]$Instancia = 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua\Larp-agua',
    [string]$Exe = '',
    [hashtable]$Ambiente = @{},
    [string]$Roteiro = '',
    [string]$Modelo = 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua\Larp-agua\data-modelo-70pct',
    [switch]$Aquecimento,
    [switch]$ExigirManifestoQuente,
    [string]$Settings = '',
    [int]$Segundos = 240,
    [int[]]$Capturas = @(),
    [int[]]$Agora = $null,
    [int[]]$Gravar = @(),
    [string]$FecharQuando = '',
    [switch]$SeriesX,
    # Modo andar (João segura W): quando o mundo carrega (2 linhas seguidas com >= $MundoDraws draws/frame,
    # depois de $AndarDepoisDe s), 3 bipes curtos = pode andar; $AndarSegundos depois, 2 bipes longos = pare.
    # A rodada fecha logo depois. 0 desliga.
    [int]$AndarSegundos = 0,
    [int]$AndarDepoisDe = 150,
    [int]$MundoDraws = 3000,
    # Sem LARP_CAPTURE: o caminho da captura muda a cada rodada e, na v1.2.4, entra na identidade do manifesto
    # quente (manifest.rs: toda LARP_* que não é só de execução), o que faria cada início refazer a lista toda.
    [switch]$SemCaptura,
    # --stream-budget <MB> do larp (o mesmo que stream_budget do options.ini); 0 = automático.
    [int]$StreamBudget = 0,
    # Série de prints da janela, o mais rápido possível, para detectar sombras piscando: 'início,fim' em s.
    # Reduzidas para 640 px de largura (JPEG) em <rodada>\serie\. Só a janela do jogo (PrintWindow).
    [string]$Serie = '',
    # Captura Tracy: 'início,segundos' (s). Exige exe com --features tracy. Grava <rodada>\captura.tracy.
    [string]$Tracy = ''
)
$ErrorActionPreference = 'Stop'
$orq = 'C:\ReC-relatorios\_work\orq'
$trava = Join-Path $orq 'lock-pesado.txt'
$raiz = 'C:\Users\joaop\Projetos\CNF-v1.2.3-agua'

$Instancia = (Resolve-Path -LiteralPath $Instancia).ProviderPath
$bin = Join-Path $Instancia 'bin'
if (-not $Exe) { $Exe = Join-Path $bin 'larp.exe' }
if (!(Test-Path -LiteralPath $Exe -PathType Leaf)) {
    throw "Runtime ausente em $Exe. Passe -Exe com o binário do braço ou restaure a versão oficial pelo acervo."
}
$game = (Get-Content (Join-Path $Instancia 'game-dir.txt') -TotalCount 1).Trim()
$title = Join-Path $game 'game_scarlett_master.exe'
if (-not (Test-Path $title)) { throw "jogo ausente: $title" }

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$run = Join-Path $raiz "medicoes\agua-$stamp-$Rotulo"
$cap = Join-Path $run 'captura'
New-Item -ItemType Directory -Path $run, $cap | Out-Null

Add-Type -AssemblyName System.Drawing
Add-Type @'
using System; using System.Runtime.InteropServices;
public static class Jan {
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr h, ref POINT p);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint flags);
  public struct RECT { public int L, T, R, B; }
  public struct POINT { public int X, Y; }
}
'@

function Get-InventarioDados([string]$Pasta) {
    $itens = @(Get-ChildItem -LiteralPath $Pasta -Force -Recurse)
    if ($itens | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint } | Select-Object -First 1) {
        throw "Junção ou link inesperado na árvore de dados: $Pasta"
    }
    $arquivos = @{}
    [long]$bytes = 0
    foreach ($arquivo in $itens | Where-Object { !$_.PSIsContainer }) {
        $nome = [IO.Path]::GetRelativePath($Pasta, $arquivo.FullName)
        $arquivos[$nome] = "$($arquivo.Length):$((Get-FileHash -LiteralPath $arquivo.FullName).Hash)"
        $bytes += $arquivo.Length
    }
    [pscustomobject]@{ Arquivos = $arquivos; Bytes = $bytes }
}

function Get-Manifesto([string]$Caminho) {
    if (!$Caminho -or !(Test-Path -LiteralPath $Caminho -PathType Leaf)) { return }
    $stream = [IO.File]::OpenRead($Caminho)
    try {
        $len = $stream.Length
        $cabecalho = [byte[]]::new(40)
        if ($len -lt 72 -or ($len - 40) % 32 -ne 0 -or
            $stream.Read($cabecalho, 0, 40) -ne 40 -or
            [Text.Encoding]::ASCII.GetString($cabecalho, 0, 8) -cne 'VICMAN01') { return }
    } finally { $stream.Dispose() }
    [pscustomobject]@{
        Sha = (Get-FileHash -LiteralPath $Caminho).Hash
        Identidade = [Convert]::ToHexString($cabecalho, 8, 32)
        Entradas = ($len - 40) / 32
    }
}

function Copy-Manifesto([string]$Origem, [string]$Destino) {
    $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Destino))
    $tmp = "$Destino.$([guid]::NewGuid().ToString('N')).tmp"
    try {
        [IO.File]::Copy($Origem, $tmp)
        [IO.File]::Move($tmp, $Destino, $true)
    } finally { [IO.File]::Delete($tmp) }
}

function Get-PastaBlobs([string]$Cache) {
    $raizBlobs = Join-Path $Cache 'pipelines'
    if (!(Test-Path -LiteralPath $raizBlobs -PathType Container)) { return }
    $pastas = @(Get-ChildItem -LiteralPath $raizBlobs -Directory -Filter 'blobs-*')
    if ($pastas.Count -gt 1) { throw "Mais de uma pasta blobs-* em $raizBlobs; não há destino inequívoco" }
    if ($pastas.Count -eq 1) { $pastas[0].FullName }
}

function Get-ShaTexto([string]$Texto) {
    [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($Texto)))
}

function Get-PastaManifestos([string]$Blobs) {
    Join-Path (Join-Path $raiz 'manifestos') (Get-ShaTexto $Blobs)
}

function Write-Estado($obj) { $obj | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $run 'resultado.json') -Encoding utf8 }
function Save-Janela($p, $nome) {
    $p.Refresh(); $h = $p.MainWindowHandle
    if ($h -eq [IntPtr]::Zero) { return $null }
    $r = New-Object Jan+RECT; [void][Jan]::GetClientRect($h, [ref]$r)
    $pt = New-Object Jan+POINT; [void][Jan]::ClientToScreen($h, [ref]$pt)
    $w = $r.R - $r.L; $hh = $r.B - $r.T
    if ($w -le 0 -or $hh -le 0) { return $null }
    # Só o conteúdo da própria janela do jogo (PrintWindow, PW_CLIENTONLY|PW_RENDERFULLCONTENT),
    # nunca uma cópia da tela: outra janela por cima (do João) não pode entrar no print.
    $bmp = New-Object System.Drawing.Bitmap $w, $hh
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $dc = $g.GetHdc(); $ok = [Jan]::PrintWindow($h, $dc, 3); $g.ReleaseHdc($dc); $g.Dispose()
    $frente = ([Jan]::GetForegroundWindow() -eq $h)
    if (-not $ok) { $bmp.Dispose(); return [pscustomobject]@{ arquivo = $null; frente = $frente; erro = 'PrintWindow falhou' } }
    $f = Join-Path $run "$nome.png"; $bmp.Save($f, [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
    [pscustomobject]@{ arquivo = $f; frente = $frente }
}

$estado = [ordered]@{ rotulo = $Rotulo; inicio = (Get-Date -Format o); exe = $Exe
    instancia = $Instancia; ambiente = $Ambiente; roteiro = $Roteiro; segundos = $Segundos; capturas = @(); prints = @(); gravador = @() }
# Espera (até 90 min) a trava pesada e outro larp saírem, por exemplo um build de delegado entre dois braços.
# A trava é tomada atomicamente (CreateNew), como no build-larp.ps1. A pausa do João encerra na hora.
$esperaIni = Get-Date
while ($true) {
    if (Test-Path (Join-Path $orq 'pausa-fila.txt')) { throw 'fila pausada pelo João (pausa-fila.txt): não rodo' }
    if (!(Test-Path $trava) -and !(Get-Process larp -ErrorAction SilentlyContinue)) {
        try {
            $s = [IO.File]::Open($trava, 'CreateNew', 'Write', 'Read'); $w = [IO.StreamWriter]::new($s)
            try { $w.WriteLine("rodar-agua2 $Rotulo pid=$PID desde $(Get-Date -Format o)") } finally { $w.Dispose() }
            break
        } catch [IO.IOException] { }
    }
    if (((Get-Date) - $esperaIni).TotalMinutes -gt 90) { throw "trava pesada ocupada há 90 min: $(Get-Content $trava -Raw -ErrorAction SilentlyContinue)" }
    Start-Sleep -Seconds 5
}

$p = $null
$ativo = $null
$dadosCriados = $false
$juncaoCriada = $false
$estado.aquecimento = [bool]$Aquecimento
try {
    $estado.exe_sha256 = (Get-FileHash -LiteralPath $Exe).Hash
    $origem = (Resolve-Path -LiteralPath $Modelo).ProviderPath
    if ((Get-Item -LiteralPath $origem -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw "O modelo deve ser uma pasta real: $origem"
    }
    if ($Ambiente.ContainsKey('LARP_DATA_DIR')) { throw 'LARP_DATA_DIR é reservado ao harness2' }
    # O runtime hasheia o valor literal de LARP_DATA_DIR. A junção fica estável
    # entre rodadas e, sob a trava, aponta para a cópia exclusiva desta rodada.
    $dados = Join-Path $Instancia "data-run-$stamp-$([guid]::NewGuid().ToString('N'))"
    $aliasDados = Join-Path $Instancia 'data-run-harness2'
    if (Get-Item -LiteralPath $aliasDados -Force -ErrorAction SilentlyContinue) {
        throw "Caminho de junção já ocupado: $aliasDados"
    }
    $esperado = Get-InventarioDados $origem
    if (!$esperado.Arquivos.Count) { throw "Modelo de dados vazio: $origem" }
    $null = New-Item -ItemType Directory -Path $dados
    $dadosCriados = $true
    & robocopy $origem $dados /E /COPY:DAT /DCOPY:T /R:1 /W:1 /XJ /NFL /NDL /NP |
        Set-Content -LiteralPath (Join-Path $run 'copia-dados.log') -Encoding utf8
    $estado.robocopy_codigo = $LASTEXITCODE
    if ($LASTEXITCODE -ge 8) { throw "Robocopy do modelo: $LASTEXITCODE" }
    $copiado = Get-InventarioDados $dados
    if ($esperado.Arquivos.Count -ne $copiado.Arquivos.Count -or $esperado.Bytes -ne $copiado.Bytes) {
        throw 'Contagem de arquivos ou bytes da cópia diverge do modelo'
    }
    foreach ($nome in $esperado.Arquivos.Keys) {
        if ($esperado.Arquivos[$nome] -cne $copiado.Arquivos[$nome]) {
            throw "Tamanho ou SHA-256 diverge na cópia: $nome"
        }
    }
    $estado.dados_temporarios = $dados
    $estado.dados_copia = @{ arquivos = $copiado.Arquivos.Count; bytes = $copiado.Bytes; sha256_conferido = $true }
    $null = New-Item -ItemType Junction -Path $aliasDados -Target $dados
    $juncaoCriada = $true
    $data = $aliasDados
    $ini = Join-Path $data '7952987A\settings.ini'
    if ($Settings) {
        New-Item -ItemType Directory -Force (Split-Path $ini) | Out-Null
        Copy-Item -LiteralPath $Settings -Destination $ini -Force
    }
    if (Test-Path $ini) { $estado.settings_sha256 = (Get-FileHash $ini).Hash; Copy-Item $ini (Join-Path $run 'settings-usado.ini') }
    if ($Roteiro) { Copy-Item $Roteiro (Join-Path $run 'roteiro.txt') }

    Get-ChildItem env:LARP_* | ForEach-Object { Remove-Item "env:$($_.Name)" }
    $env:LARP_CACHE_DIR = Join-Path $Instancia 'cache'
    $env:LARP_DATA_DIR = $data
    $env:LARP_FRAME_RATE = '60'
    $env:LARP_DLSS_PATH = Join-Path $bin 'dlss'
    $env:LARP_FSR_PATH = Join-Path $bin 'fsr'
    $env:LARP_DS_TRIGGERS = '1'
    $env:LARP_PROMPTS = 'auto'
    $env:LARP_TRAINER = '1'
    if (-not $SemCaptura) { $env:LARP_CAPTURE = $cap }
    if ($Roteiro) { $env:LARP_INPUT_SCRIPT = $Roteiro }
    foreach ($k in $Ambiente.Keys) { Set-Item "env:$k" ([string]$Ambiente[$k]) }
    $estado.ambiente_efetivo = @(Get-ChildItem env:LARP_* | ForEach-Object { "$($_.Name)=$($_.Value)" })


    # Mantém chaves independentes para os braços; a instrumentação CARD_TIMES
    # e RT_CARD_DETAIL é runtime-only e compartilha o aquecimento de release.
    [string[]]$envChave = @(Get-ChildItem Env: | Where-Object {
        $_.Name -match '^(LARP_|VKD3D_)' -and $_.Name -notin 'LARP_CARD_TIMES', 'LARP_RT_CARD_DETAIL'
    } | ForEach-Object { "$($_.Name)=$($_.Value)" })
    [Array]::Sort($envChave, [StringComparer]::Ordinal)
    $chave = "$($estado.exe_sha256)-$(Get-ShaTexto (ConvertTo-Json -InputObject $envChave -Compress))"
    $estado.manifesto = @{ chave = $chave; inicio = 'sem_pasta_blobs'; instalado = $false; salvo = $false }
    $estado.manifesto_quente = $false
    $blobs = Get-PastaBlobs $env:LARP_CACHE_DIR
    if ($blobs) {
        $pastaManifestos = Get-PastaManifestos $blobs
        $ativo = Join-Path $blobs 'warm-manifest-v1.bin'
        $arquivo = Join-Path $pastaManifestos "$chave.bin"
        $corrente = Get-Manifesto $ativo
        $guardado = Get-Manifesto $arquivo
        $dono = $null
        if ($corrente -and (Test-Path -LiteralPath $pastaManifestos -PathType Container)) {
            $iguais = @(Get-ChildItem -LiteralPath $pastaManifestos -File -Filter '*.bin' |
                Where-Object { (Get-FileHash -LiteralPath $_.FullName).Hash -eq $corrente.Sha })
            if ($iguais.Count -eq 1) { $dono = $iguais[0].FullName }
        }
        if ($guardado) {
            if ($corrente.Sha -ne $guardado.Sha) {
                if ($dono) {
                    Copy-Manifesto $ativo $dono
                } elseif (Test-Path -LiteralPath $ativo -PathType Leaf) {
                    $shaAtivo = (Get-FileHash -LiteralPath $ativo).Hash
                    $semDono = Join-Path $pastaManifestos "sem-dono\$shaAtivo.bin"
                    if (!(Test-Path -LiteralPath $semDono)) { Copy-Manifesto $ativo $semDono }
                }
                Copy-Manifesto $arquivo $ativo
            }
            $estado.manifesto.inicio = 'armazem'
            $estado.manifesto.instalado = $true
        } elseif ($dono) {
            Copy-Manifesto $ativo $dono
            Remove-Item -LiteralPath $ativo
            $estado.manifesto.inicio = 'frio_ativo_preservado'
        } elseif (Test-Path -LiteralPath $ativo -PathType Leaf) {
            $estado.manifesto.inicio = 'ativo_sem_dono_mantido'
        } else {
            $estado.manifesto.inicio = 'frio_sem_ativo'
        }
    }
    if ($ExigirManifestoQuente -and !$estado.manifesto.instalado) {
        throw "Aquecimento sem manifesto no armazém para a chave $chave"
    }
    $shaPartida = if ($ativo -and (Test-Path -LiteralPath $ativo -PathType Leaf)) {
        (Get-FileHash -LiteralPath $ativo).Hash
    }
    if (Test-Path -LiteralPath (Join-Path $orq 'pausa-fila.txt')) { throw 'fila pausada pelo João antes de abrir o jogo' }

    $args_ = @('run', "`"$title`"", '--execute')
    if (-not $SeriesX) { $args_ += @('--console', 'series-s') }
    if ($StreamBudget -gt 0) { $args_ += @('--stream-budget', "$StreamBudget") }
    $estado.stream_budget = $StreamBudget
    $args_ += @('--', '-skipToIIS')
    Set-Location $Instancia
    $t0 = Get-Date
    $estado.t0 = $t0.ToString('o')
    $andarFase = if ($AndarSegundos -gt 0) { 'esperando mundo' } else { 'desligado' }
    $proxChecagem = 0; $fecharEm = $null
    $p = Start-Process -FilePath $Exe -ArgumentList $args_ -NoNewWindow -PassThru `
        -RedirectStandardOutput (Join-Path $run 'play.log') -RedirectStandardError (Join-Path $run 'play.log.err')
    $null = $p.Handle
    $estado.pid = $p.Id
    $pend = [System.Collections.Generic.List[int]]::new(); $Capturas | Sort-Object | ForEach-Object { $pend.Add($_) }
    $frente = $false
    $grav = [System.Collections.Generic.List[int]]::new(); $Gravar | Sort-Object | ForEach-Object { $grav.Add($_) }
    while (-not $p.HasExited) {
        $s = ((Get-Date) - $t0).TotalSeconds
        if ($grav.Count -gt 0 -and $s -ge $grav[0]) {
            $grav.RemoveAt(0); Set-Content -LiteralPath (Join-Path $cap 'rec') -Value '' -Encoding ascii
            $estado.gravador += [math]::Round($s, 1)
        }
        if (-not $frente) {
            $p.Refresh()
            if ($p.MainWindowHandle -ne [IntPtr]::Zero) {
                [void][Jan]::ShowWindow($p.MainWindowHandle, 3); [void][Jan]::SetForegroundWindow($p.MainWindowHandle)
                $frente = $true; $estado.janela_s = [math]::Round($s, 1)
            }
        }
        if ($pend.Count -gt 0 -and $s -ge $pend[0]) {
            $n = $pend[0]; $pend.RemoveAt(0)
            if ($null -eq $Agora -or $Agora.Count -eq 0 -or $Agora -contains $n) { Set-Content -LiteralPath (Join-Path $cap 'now') -Value '' -Encoding ascii }
            $pr = Save-Janela $p ("print-{0:D4}s" -f $n)
            $estado.capturas += $n; if ($pr) { $estado.prints += $pr }
        }
        if ($andarFase -eq 'esperando mundo' -and $s -ge $AndarDepoisDe -and $s -ge $proxChecagem) {
            $proxChecagem = $s + 2
            $ds = @(Get-Content -LiteralPath (Join-Path $run 'play.log.err') -Tail 60 -ErrorAction SilentlyContinue |
                Select-String -Pattern '(\d+) draws/frame' | ForEach-Object { [int]$_.Matches[0].Groups[1].Value })
            if ($ds.Count -ge 2 -and $ds[-1] -ge $MundoDraws -and $ds[-2] -ge $MundoDraws) {
                $pr = Save-Janela $p 'print-andar-inicio'; if ($pr) { $estado.prints += $pr }
                foreach ($i in 1..3) { [Console]::Beep(1000, 150); Start-Sleep -Milliseconds 120 }
                $estado.andar_inicio_s = [math]::Round(((Get-Date) - $t0).TotalSeconds, 1)
                $andarFase = 'andando'
            }
        }
        if ($andarFase -eq 'andando' -and $s -ge $estado.andar_inicio_s + $AndarSegundos) {
            $estado.andar_fim_s = [math]::Round($s, 1)
            foreach ($i in 1..2) { [Console]::Beep(500, 600); Start-Sleep -Milliseconds 200 }
            $pr = Save-Janela $p 'print-andar-fim'; if ($pr) { $estado.prints += $pr }
            $andarFase = 'terminado'; $fecharEm = $s + 3
        }
        if ($null -ne $fecharEm -and $s -ge $fecharEm) { break }
        if ($Tracy -and -not $estado.tracy_inicio_s) {
            $ti, $td = $Tracy -split ',' | ForEach-Object { [int]$_ }
            if ($s -ge $ti) {
                $tc = 'C:\Users\joaop\Projetos\ferramentas-perf\tracy-0.14.1\bin\tracy-capture.exe'
                $tp = Start-Process -FilePath $tc -ArgumentList @('-o', (Join-Path $run 'captura.tracy'), '-a', '127.0.0.1', '-s', "$td", '-f') `
                    -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $run 'tracy-capture.out.txt') -RedirectStandardError (Join-Path $run 'tracy-capture.err.txt')
                $estado.tracy_inicio_s = [math]::Round($s, 1); $estado.tracy_pid = $tp.Id
            }
        }
        if ($Serie) {
            $si, $sf = $Serie -split ',' | ForEach-Object { [double]$_ }
            if ($s -ge $si -and $s -lt $sf) {
                $serieDir = Join-Path $run 'serie'
                if (!(Test-Path $serieDir)) { New-Item -ItemType Directory -Force $serieDir | Out-Null; $estado.serie = @() }
                $jpg = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object MimeType -eq 'image/jpeg'
                $ep = New-Object System.Drawing.Imaging.EncoderParameters 1
                $ep.Param[0] = New-Object System.Drawing.Imaging.EncoderParameter ([System.Drawing.Imaging.Encoder]::Quality), 92L
                while ($s -lt $sf -and -not $p.HasExited) {
                    $p.Refresh(); $h = $p.MainWindowHandle
                    $r = New-Object Jan+RECT; [void][Jan]::GetClientRect($h, [ref]$r)
                    $w = $r.R - $r.L; $hh = $r.B - $r.T
                    if ($w -gt 0 -and $hh -gt 0) {
                        $bmp = New-Object System.Drawing.Bitmap $w, $hh
                        $g = [System.Drawing.Graphics]::FromImage($bmp)
                        $dc = $g.GetHdc(); $ok = [Jan]::PrintWindow($h, $dc, 3); $g.ReleaseHdc($dc); $g.Dispose()
                        if ($ok) {
                            $sw = 640; $sh = [int]($hh * 640 / $w)
                            $small = New-Object System.Drawing.Bitmap $bmp, $sw, $sh
                            $t = [math]::Round(((Get-Date) - $t0).TotalSeconds, 3)
                            $small.Save((Join-Path $serieDir ("{0:D5}-{1:F3}.jpg" -f $estado.serie.Count, $t)), $jpg, $ep)
                            $small.Dispose(); $estado.serie += $t
                        }
                        $bmp.Dispose()
                    }
                    $s = ((Get-Date) - $t0).TotalSeconds
                }
            }
        }
        if ($s -ge $Segundos) { if ($andarFase -eq 'esperando mundo' -or $andarFase -eq 'andando') { $estado.andar_falha = "limite de $Segundos s na fase '$andarFase'" }; break }
        if ($FecharQuando -and ([int]$s % 5 -eq 0) -and (Select-String -LiteralPath (Join-Path $run 'play.log.err') -Pattern $FecharQuando -Quiet)) {
            $estado.fechar_quando_s = [math]::Round($s, 1); Start-Sleep -Seconds 5; break
        }
        Start-Sleep -Milliseconds 250
    }
    if (-not $p.HasExited) {
        $p.Refresh(); $estado.fechamento = 'SC_CLOSE'
        [void][Jan]::PostMessage($p.MainWindowHandle, 0x0112, [IntPtr]0xF060, [IntPtr]::Zero)
        if (-not $p.WaitForExit(120000)) { $estado.fechamento = 'forçado após 120 s (conferir blobs)'; $p.Kill(); $p.WaitForExit() }
    } else { $estado.fechamento = 'saiu sozinho' }
    $estado.codigo = $p.ExitCode
    $estado.duracao_s = [math]::Round(((Get-Date) - $t0).TotalSeconds, 1)
    $estado.pngs_larp = @(Get-ChildItem $cap -Filter *.png | ForEach-Object Name)

    $playedLog = Join-Path $run 'play.log.err'
    $estado.manifesto_quente = [bool](Select-String -LiteralPath $playedLog -SimpleMatch 'pipeline warm manifest: loaded' -Quiet)
    if ($estado.codigo -eq 0 -and $estado.fechamento -eq 'SC_CLOSE') {
        $blobsFinal = Get-PastaBlobs $env:LARP_CACHE_DIR
        if ($blobs -and $blobsFinal -ne $blobs) { throw 'Pasta de blobs mudou durante a rodada' }
        if ($blobsFinal) {
            $ativo = Join-Path $blobsFinal 'warm-manifest-v1.bin'
            $final = Get-Manifesto $ativo
            if ($final -and ($estado.manifesto_quente -or $final.Sha -ne $shaPartida)) {
                $arquivo = Join-Path (Get-PastaManifestos $blobsFinal) "$chave.bin"
                Copy-Manifesto $ativo $arquivo
                $estado.manifesto.salvo = $true
                $estado.manifesto.identidade = $final.Identidade
                $estado.manifesto.entradas = $final.Entradas
            }
        }
    }
    if ($ExigirManifestoQuente -and !$estado.manifesto_quente) {
        throw 'O runtime não confirmou a leitura do manifesto durante a rodada medida'
    }
    if ($Aquecimento -and !$estado.manifesto.salvo) {
        throw 'O aquecimento não produziu um manifesto atribuível a este braço'
    }

} catch {
    $estado.erro = $_.Exception.Message
    throw
} finally {
    try {
        if ($p -and !$p.HasExited) {
            $p.Refresh()
            [void][Jan]::PostMessage($p.MainWindowHandle, 0x0112, [IntPtr]0xF060, [IntPtr]::Zero)
            if (!$p.WaitForExit(120000)) { $p.Kill(); $p.WaitForExit() }
            $estado.codigo = $p.ExitCode
            $estado.fechamento = 'encerrado após erro no harness2'
        }
        if ($juncaoCriada) {
            $link = Get-Item -LiteralPath $aliasDados -Force
            if ($link.LinkType -ne 'Junction' -or $link.LinkTarget -ine $dados) {
                throw "A junção não aponta para os dados desta rodada: $aliasDados"
            }
            [IO.Directory]::Delete($aliasDados, $false)
        }
        if ($dadosCriados) {
            $resolvido = (Resolve-Path -LiteralPath $dados).ProviderPath
            $item = Get-Item -LiteralPath $resolvido -Force
            if ($resolvido -ine $dados -or $item.Parent.FullName -ine $Instancia -or
                $item.Name -notmatch '^data-run-\d{8}-\d{6}-[0-9a-f]{32}$' -or
                ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw "Limpeza recusada fora da cópia desta rodada: $resolvido"
            }
            Remove-Item -LiteralPath $resolvido -Recurse -Force
            $estado.dados_limpos = $true
        }
    } catch {
        $estado.erro_limpeza = $_.Exception.Message
        throw
    } finally {
        try {
            $estado.fim = (Get-Date -Format o)
            Write-Estado $estado
        } finally {
            if ((!$p -or $p.HasExited) -and (Test-Path -LiteralPath $trava) -and
                ((Get-Content -LiteralPath $trava -Raw) -match "pid=$PID ")) {
                Remove-Item -LiteralPath $trava
            }
            Write-Host "rodada: $run"
        }
    }
}
