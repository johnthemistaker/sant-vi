#Requires -Version 7.5
# Reproduz somente testes de CPU. Sem jogo, preload, GPU ou automação de entrada.
param([switch]$Recompilar)
$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
Set-Location "$lab/p0"
if((Get-Process -Name cargo,rustc,vodka,larp,vereda,test-p0 -ErrorAction SilentlyContinue) -or (Test-Path 'C:/ReC-relatorios/_work/orq/lock-pesado.txt')){throw 'Máquina ocupada'}
if((Get-PSDrive S).Free -lt 8GB){throw 'Espaço em S insuficiente'}
$me=Get-Process -Id $PID
$me.PriorityClass='BelowNormal'
$me.ProcessorAffinity=[intptr]3
foreach($k in [Environment]::GetEnvironmentVariables().Keys){
 if($k -match '^(LARP_|SANT_|CLANCY_|DARNER_)'){[Environment]::SetEnvironmentVariable($k,$null,'Process')}
}
$env:TEMP=$env:TMP="$lab/temp"
$env:LARP_NVPROFILE_READONLY='1'
$env:CARGO_HOME='S:/Sant-VI-dev/vodka-20261210/cargo-home'
$env:PATH='C:/Users/joaop/.cargo/bin;'+$env:PATH
$env:CARGO_TARGET_DIR="$lab/target"
$env:RAYON_NUM_THREADS=$env:CARGO_BUILD_JOBS='1'
$head=git rev-parse HEAD
$rev=git rev-parse --short HEAD
$manifest=Get-Content "$lab/experimento/$rev/manifesto-offline.json" -Raw | ConvertFrom-Json -AsHashtable
if($head -ne $manifest.revision -or (git status --porcelain)){throw 'Revisão diferente da auditada'}
$env:VODKA_BUILD_ID="sant-p0-$head"
$tag="$rev-$(Get-Date -Format yyyyMMddHHmmss)"
$t="$lab/bin/$rev/test-p0.exe"
if((Get-FileHash $t).Hash -ine $manifest.qa_sha256){throw 'Runner divergente'}
if($Recompilar){
 $dest=New-Item -ItemType Directory -Path "$lab/bin/$tag"
 cargo test --locked --offline --release -j1 -p larp-gpu --lib --no-run
 if($LASTEXITCODE){throw 'Compilação dos testes'}
 $t=Join-Path $dest.FullName 'test-p0.exe'
 Copy-Item "$lab/target/release/deps/larp_gpu-9bba2b304d25d2a9.exe" $t
 cargo build --release --locked --offline -j1 -p larp --bin vodka
 if($LASTEXITCODE){throw 'Compilação da release'}
 Copy-Item "$lab/target/release/vodka.exe","$lab/target/release/vodka.d" $dest.FullName
 Copy-Item "$lab/p0/target/shader-replace" $dest.FullName -Recurse
 Get-FileHash "$($dest.FullName)/vodka.exe"
}
& "$lab/cpu-p0.ps1" -Test $t -Tag $tag
if($LASTEXITCODE){throw 'Falha em testes de CPU'}
Set-Location $lab
python -X utf8 -B medir_p0.py "checks-$tag.log"
if($LASTEXITCODE){throw 'Falha na comparação'}
Write-Output "Resultados em $lab/evidence/checks-$tag-metrics.json"
