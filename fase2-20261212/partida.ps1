#Requires -Version 7.5
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Perfil,[switch]$Jogar)
$ErrorActionPreference='Stop'
$pacote=$PSScriptRoot
. 'C:/Users/joaop/Projetos/Lancador/procedimento.ps1'
$seco=(!$Jogar -or $env:SANT_SOMENTE_CONFERIR -eq '1')
$python='C:/Users/joaop/AppData/Local/Programs/Python/Python312/python.exe'
$manifestPath="$pacote/candidata/manifest.json"
function Conferir-FaseDois([string]$Arquivo,[string]$Soma) {
 Confirmar-Caminho $Arquivo
 if((Get-FileHash -LiteralPath $Arquivo -Algorithm SHA256).Hash -ine $Soma){throw "Conteúdo divergente em $Arquivo"}
}
Conferir-FaseDois $manifestPath '@MANIFEST@'
$m=Get-Content -LiteralPath $manifestPath -Raw|ConvertFrom-Json -AsHashtable
if(!$m.profiles.Contains($Perfil)){throw 'Perfil ausente no manifesto'}
$perfilAB=$m.profiles[$Perfil]
$arm=$perfilAB.arm
$base=Join-Path $pacote $arm
$bin=Join-Path $base 'bin/vodka.exe'
$titulo=$m.title.file
Conferir-FaseDois $titulo $m.title.sha256
foreach($pair in $m.support.GetEnumerator()){Conferir-FaseDois "$pacote/$($pair.Key)" $pair.Value}
foreach($pair in $m.intel.GetEnumerator()){Conferir-FaseDois "$($m.common.LARP_XESS_PATH)/$($pair.Key)" $pair.Value}
Confirmar-Arvore $base
$payload=if($arm -eq 'controle'){$m.controlFiles}else{$m.files}
foreach($item in $payload){
 $file=Join-Path $base $item.name
 if((Get-FileHash -LiteralPath $file).Hash -ine $item.sha256){throw "Arquivo divergente em $file"}
}
if(@(Get-ChildItem $base -File -Recurse -Force).Count -ne ($payload.Count + [int]($arm -eq 'candidata'))){throw "Arquivo adicional em $base"}
$chave=(Get-Date -Format 'yyyyMMdd-HHmmss-')+[guid]::NewGuid().ToString('N').Substring(0,12)
$privado=Join-Path (Split-Path -Parent $pacote) "sessoes/$chave"
Confirmar-Caminho $privado
$op=[ordered]@{}
foreach($map in @($m.common,$m[$arm],$perfilAB.env)){
 foreach($kv in $map.GetEnumerator()){
  if($null -eq $kv.Value){$op.Remove($kv.Key)}
  else{$op[$kv.Key]=([string]$kv.Value).Replace('{base}',$base).Replace('{run}',$privado)}
 }
}
$op.LARP_GAME_DIR=Split-Path -Parent $titulo
$op.LARP_CACHE_DIR=Join-Path $privado 'cache'
$op.LARP_DATA_DIR=Join-Path $privado 'data'
$op.TEMP=$op.TMP=Join-Path $privado 'temp'
$iniciar=[Diagnostics.ProcessStartInfo]::new($bin)
$iniciar.WorkingDirectory=$privado
$iniciar.UseShellExecute=$false
$iniciar.CreateNoWindow=$true
$iniciar.RedirectStandardOutput=$iniciar.RedirectStandardError=$true
foreach($k in @($iniciar.Environment.Keys)){
 if($k -match '^(LARP_|CLANCY_|VKD3D_|SANT_|DARNER_)'){[void]$iniciar.Environment.Remove($k)}
}
foreach($p in $op.GetEnumerator()){$iniciar.Environment[$p.Key]=[string]$p.Value}
foreach($a in @('run',$titulo,'--execute','--console',$m.console,'--stream-budget',[string]$m.streamBudget)){$iniciar.ArgumentList.Add($a)}
function Ler-PerfilSant {
 $q=& $python -I -B "$pacote/consultar-perfil.py" $arm
 if($LASTEXITCODE -or "$q" -notmatch 'in_larp= True .*value= 0x40000000\s*$'){throw "Perfil NVIDIA não confirmado. Nenhum ajuste aplicado. $q"}
 return "$q"
}
function Conferir-EstadoSant([string]$modo){
 $r=& $python -I -B "$pacote/estado.py" $modo $chave
 if($LASTEXITCODE){throw "Falha na conferência do estado privado ($modo)"}
 return ($r|ConvertFrom-Json -AsHashtable)
}
$resumo=[ordered]@{dry=$seco;profile=$Perfil;revision=$m.revisions[$arm];exe=$bin;cwd=$privado;arguments=@($iniciar.ArgumentList);environment=$op;nv=(Ler-PerfilSant);image=$m.support['estado.json']}
if($seco){
 $resumo.state=Conferir-EstadoSant seco
 $resumo|ConvertTo-Json -Depth 6
 return
}
$usuario=[Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
if($usuario.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){throw 'Abra normalmente, sem administrador.'}
function Confirmar-FilaSant {
 Confirmar-PCDisponivel
 if((Test-Path $pausa) -or (Test-Path $alerta) -or (Test-Path $travaArquivo) -or (Get-Process vereda -ErrorAction SilentlyContinue)){throw 'Fila ocupada, em pausa ou com alerta.'}
}
Confirmar-FilaSant
$owner="owner=sant-f2-$chave pid=$PID"
Entrar-Trava $owner $false
try {
 Confirmar-FilaSant
 Write-Host "Sant-VI $Perfil | Preparando uma cópia independente e conferindo os hashes..."
 $resumo.state=Conferir-EstadoSant copiar
 $logsAB=Join-Path $privado 'logs'
 Confirmar-FilaSant
 $resumo.nv=Ler-PerfilSant
 $resumo.drs=@(Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin'|Select-Object Path,Hash)
 $resumo|ConvertTo-Json -Depth 6|Set-Content "$logsAB/config.json" -Encoding utf8NoBOM
 Write-Host "Series X | Full | 1080p | DLSS Quality (K) 2/3 | FrameGen OFF | $($op.LARP_FRAME_RATE) FPS"
 Write-Host "Logs em $logsAB. Mantenha esta janela aberta até terminar a conferência final."
 $code=-1
 $inicio=Get-Date -Format o
 try {
  $outStream=[IO.File]::Open("$logsAB/play.log",[IO.FileMode]::CreateNew)
  try {
   $errStream=[IO.File]::Open("$logsAB/play.err",[IO.FileMode]::CreateNew)
   try {
    $proc=[Diagnostics.Process]::Start($iniciar)
    try {
     $io=[Threading.Tasks.Task[]]@($proc.StandardOutput.BaseStream.CopyToAsync($outStream),$proc.StandardError.BaseStream.CopyToAsync($errStream))
     $proc.WaitForExit()
     [Threading.Tasks.Task]::WaitAll($io)
     $code=$proc.ExitCode
    }finally{$proc.Dispose()}
   }finally{$errStream.Dispose()}
  }finally{$outStream.Dispose()}
 }finally{
  $fim=[ordered]@{start=$inicio;end=(Get-Date -Format o);exit=$code;drs=@(Get-FileHash 'C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb*.bin'|Select-Object Path,Hash)}
  $fim|ConvertTo-Json -Depth 5|Set-Content "$logsAB/exit.json"
  Conferir-EstadoSant fim|ConvertTo-Json|Set-Content "$logsAB/delta.json"
  if(($fim.drs.Hash -join ',') -ne ($resumo.drs.Hash -join ',')){throw 'Banco DRS divergente ao fim da passagem. Não prossiga com este par.'}
 }
 if($code -ne 0){throw "Saída $code. Consulte $logsAB/play.err"}
}finally{Remover-MarcadorProprio $trava $owner}
