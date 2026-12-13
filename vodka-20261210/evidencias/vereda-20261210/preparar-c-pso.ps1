#Requires -Version 7.5
param([Parameter(Mandatory)][string]$Commit)
$ErrorActionPreference='Stop'
. 'C:/Users/joaop/Projetos/Lancador/procedimento.ps1'
. 'C:/Users/joaop/Projetos/Lancador/save-isolado.ps1'
Confirmar-PCDisponivel
$lab='C:\Sant-VI-dev\vodka-20261210'
$dev='S:\Sant-VI-dev\vodka-20261210'
$dst="$lab\instancias\C-pso"
$base="$lab\instancias\A-original"
$build="$dev\target\release\vodka.exe"
Confirmar-Caminho $dst
if(Test-Path -LiteralPath $dst){throw 'Instância experimental já existe'}
$flags=@('/E','/XJ','/MT:8','/R:1','/W:1','/NFL','/NDL','/NJH','/NJS','/NP','/XF','vodka.exe')
& robocopy "$base\bin" "$dst\bin" @flags
if($LASTEXITCODE -ge 8){throw 'Falha ao preparar as dependências privadas'}
& robocopy "$base\bin" "$dst\bin" @flags /L
if($LASTEXITCODE -ne 0){throw 'Dependências privadas divergentes'}
Copy-Item -LiteralPath $build -Destination "$dst\bin\vodka.exe"
$hash=Hash-Arquivo $build
if($hash -cne (Hash-Arquivo "$dst\bin\vodka.exe")){throw 'SHA da candidata divergiu'}
$slot="$base\data\7952987A"
Copiar-DadosPartidaIsolada "$dst\data" "$slot\saves" "$slot\storage" "$slot\settings.ini"
[void][IO.Directory]::CreateDirectory("$dst\temp")
$prov=Get-Content -LiteralPath "$base\origem.json" -Raw | ConvertFrom-Json
$prov.exe_sha256=$hash
$prov | Add-Member -NotePropertyName optimization_commit -NotePropertyValue $Commit
$prov | ConvertTo-Json | Set-Content -LiteralPath "$dst\origem.json" -Encoding utf8
$runner="$lab\partida-vodka.ps1"
$mirrored="$dev\partida-vodka.ps1"
Copy-Item -LiteralPath $runner -Destination "$PSScriptRoot/partida-vodka-c-sem-candidata.ps1"
Copy-Item -LiteralPath $mirrored -Destination "$PSScriptRoot/partida-vodka-s-sem-candidata.ps1"
$s=[IO.File]::ReadAllText($runner)
$old='[ValidateSet(''A-original'',''B-sonda'')]'
if(!$s.Contains($old)){throw 'Parâmetros inesperados'}
$s=$s.Replace($old,'[ValidateSet(''A-original'',''B-sonda'',''C-pso'')]')
$s=$s.Replace('[ValidateSet(''diagnostico'',''desempenho'')]','[ValidateSet(''diagnostico'',''desempenho'',''uso'')]')
$s=$s.Replace('LARP_UPSCALER_SCALE = ''quality''','LARP_UPSCALER_SCALE = ''0.6666666666666666''')
$s=$s.Replace('    [switch]$Jogar','    [switch]$SemRetencao,'+[Environment]::NewLine+'    [switch]$Jogar')
$insert=@(
'if ($Perfil -ceq ''uso'') {',
'    $runtimeEnv[''LARP_DLSS_PRESET''] = ''K''',
'    $runtimeEnv[''LARP_FRAME_GENERATION''] = ''2x''',
'    $runtimeEnv.Remove(''LARP_WAIT_PIPELINES'')',
'}',
'if ($Braco -ceq ''C-pso'' -and !$SemRetencao) {',
'    $runtimeEnv[''LARP_PSO_RETAIN_SLOW''] = ''1''',
'}'
) -join [Environment]::NewLine
$s=$s.Replace('$arguments = @(', $insert+[Environment]::NewLine+'$arguments = @(')
foreach($p in $runner,$mirrored){[IO.File]::WriteAllText($p,$s)}
$enabled=& $runner -Braco C-pso -Perfil uso | ConvertFrom-Json
$disabled=& $runner -Braco C-pso -Perfil uso -SemRetencao | ConvertFrom-Json
if($enabled.executable_sha256 -cne $disabled.executable_sha256 -or $enabled.environment.LARP_PSO_RETAIN_SLOW -cne '1' -or $disabled.environment.LARP_PSO_RETAIN_SLOW -or $enabled.environment.LARP_DLSS_PRESET -ne 'K' -or $enabled.environment.LARP_FRAME_GENERATION -ne '2x' -or $enabled.environment.LARP_UPSCALER_SCALE -ne '0.6666666666666666' -or $enabled.environment.LARP_CACHE_DIR -cne $disabled.environment.LARP_CACHE_DIR){throw 'Modo seco divergiu'}
$enabled|ConvertTo-Json -Depth 5|Set-Content -LiteralPath "$PSScriptRoot/plano-c-pso.json" -Encoding utf8
$disabled|ConvertTo-Json -Depth 5|Set-Content -LiteralPath "$PSScriptRoot/plano-c-pso-off.json" -Encoding utf8
"PASS: candidata $Commit SHA-256 $hash, dois perfis secos no mesmo exe e cache, sem executar o jogo"
exit 0
