#Requires -Version 7.5
param([Parameter(Mandatory)][string]$Commit)
$ErrorActionPreference='Stop'
. 'C:/Users/joaop/Projetos/Lancador/procedimento.ps1'
. 'C:/Users/joaop/Projetos/Lancador/save-isolado.ps1'
Confirmar-PCDisponivel
$lab='C:\Sant-VI-dev\vodka-20261210'
$dst="$lab\instancias\D-vram"
$base="$lab\instancias\A-original"
$build=Join-Path $env:CARGO_TARGET_DIR 'release/vodka.exe'
$cache="$lab\instancias\B-sonda\cache"
Confirmar-Caminho $dst
Confirmar-Caminho $cache
if(Test-Path -LiteralPath $dst){throw 'Instância experimental já existe'}
if(!(Test-Path -LiteralPath "$cache\pipelines")){throw 'Semente privada ausente'}
$flags=@('/E','/XJ','/MT:8','/R:1','/W:1','/NFL','/NDL','/NJH','/NJS','/NP','/XF','vodka.exe')
& robocopy "$base\bin" "$dst\bin" @flags
if($LASTEXITCODE -ge 8){throw 'Falha ao preparar dependências privadas'}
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
$prov | Add-Member -NotePropertyName vram_commit -NotePropertyValue $Commit
$prov | ConvertTo-Json | Set-Content -LiteralPath "$dst\origem.json" -Encoding utf8

$runner="$lab\partida-vram.ps1"
$s=[IO.File]::ReadAllText("$lab\partida-vodka.ps1")
$original='[ValidateSet(''A-original'',''B-sonda'',''C-pso'')][string]$Braco = ''B-sonda'','
if(!$s.Contains($original)){throw 'Parâmetros do executor original divergiram'}
$s=$s.Replace($original,'[ValidateSet(''D-vram'')][string]$Braco = ''D-vram'',')
$s=$s.Replace('[string]$Perfil = ''diagnostico''','[string]$Perfil = ''uso''')
$s=$s.Replace('[switch]$SemRetencao','[switch]$SemTrim')
$s=$s.Replace('if ($Braco -ceq ''B-sonda'') { $runtimeEnv[''LARP_TEXHEAP_DETAIL''] = ''1'' }','$runtimeEnv[''LARP_TEXHEAP_DETAIL''] = ''1''')
$s=$s.Replace('if ($Braco -ceq ''C-pso'' -and !$SemRetencao) {','if (!$SemTrim) {')
$s=$s.Replace('$runtimeEnv[''LARP_PSO_RETAIN_SLOW''] = ''1''','$runtimeEnv[''LARP_TEXHEAP_TRIM_EMPTY''] = ''1''')
if(!$s.Contains('if (!$SemTrim) {') -or !$s.Contains('LARP_TEXHEAP_TRIM_EMPTY')){throw 'Flag opt-in ausente'}
[IO.File]::WriteAllText($runner,$s)
$enabled=& $runner | ConvertFrom-Json
$disabled=& $runner -SemTrim | ConvertFrom-Json
if($enabled.executable_sha256 -cne $disabled.executable_sha256 -or
   $enabled.environment.LARP_TEXHEAP_TRIM_EMPTY -cne '1' -or
   $disabled.environment.LARP_TEXHEAP_TRIM_EMPTY -or $enabled.environment.LARP_PSO_RETAIN_SLOW -or
   $enabled.environment.LARP_DLSS_PRESET -ne 'K' -or $enabled.environment.LARP_FRAME_GENERATION -ne '2x' -or
   $enabled.environment.LARP_CACHE_DIR -cne $cache -or $disabled.environment.LARP_CACHE_DIR -cne $cache){
    throw 'Modo seco divergiu'
}
$enabled | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath "$PSScriptRoot/plano-vram-on.json" -Encoding utf8
$disabled | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath "$PSScriptRoot/plano-vram-off.json" -Encoding utf8
"PASS: candidata $Commit SHA-256 $hash, mesmo EXE/cache/perfil no A/B reversível"
exit 0
