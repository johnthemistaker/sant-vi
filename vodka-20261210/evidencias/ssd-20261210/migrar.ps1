#Requires -Version 7.5
$ErrorActionPreference='Stop'
. 'C:\Users\joaop\Projetos\Lancador\procedimento.ps1'
. 'C:\Users\joaop\Projetos\Lancador\save-isolado.ps1'
Confirmar-PCDisponivel
$hdd='S:\Sant-VI-dev\vodka-20261210\instancias'
$ssd='C:\Sant-VI-dev\vodka-20261210\instancias'
$official='C:\Users\joaop\Projetos\Sant-VI\forks\vodka-0.4.15\data\7952987A'
$saveEntry=Get-Item -LiteralPath "$official\saves" -Force
$realSave=$saveEntry.ResolveLinkTarget($true).FullName
if ($realSave -ine 'C:\Users\joaop\Projetos\CNF-v1.2.4\Larp-teste\data\7952987A\saves') {throw 'Origem física inesperada'}
Confirmar-Caminho $ssd
if ((Get-Volume -DriveLetter C).SizeRemaining -lt 24GB) {throw 'Espaço insuficiente para os dois braços no SSD'}
foreach($arm in 'B-sonda','A-original') { if(Test-Path -LiteralPath "$ssd\$arm"){throw "Braço já existe: $arm"} }
function Copiar([string]$source,[string]$destination) {
    Confirmar-Caminho $source
    Confirmar-Caminho $destination
    $flags=@('/E','/XJ','/MT:8','/R:1','/W:1','/NFL','/NDL','/NJH','/NJS','/NP')
    & robocopy $source $destination @flags
    if($LASTEXITCODE -ge 8){throw "Falha de cópia ($LASTEXITCODE): $destination"}
    & robocopy $source $destination @flags /L
    if($LASTEXITCODE -ne 0){throw "Cópia divergente ($LASTEXITCODE): $destination"}
}
foreach($arm in 'B-sonda','A-original') {
    Write-Host "Semeando $arm no SSD"
    $dest="$ssd\$arm"
    $sourceCache=if($arm -eq 'B-sonda'){"$hdd\B-sonda\cache"}else{"$ssd\B-sonda\cache"}
    foreach($family in 'shaders','pipelines','dstorage'){Copiar "$sourceCache\$family" "$dest\cache\$family"}
    Copiar "$hdd\$arm\bin" "$dest\bin"
    $p=Get-Content -LiteralPath "$hdd\$arm\origem.json" -Raw | ConvertFrom-Json
    if((Hash-Arquivo "$dest\bin\vodka.exe") -cne $p.exe_sha256){throw "Binário divergente: $arm"}
    Copiar-DadosPartidaIsolada "$dest\data" $realSave "$official\storage" "$official\settings.ini"
    [void][IO.Directory]::CreateDirectory("$dest\temp")
    $p.cache_seed=$sourceCache
    $p.settings_seed_sha256=Hash-Arquivo "$official\settings.ini"
    $p | ConvertTo-Json | Set-Content -LiteralPath "$dest\origem.json" -Encoding utf8
}
exit 0

