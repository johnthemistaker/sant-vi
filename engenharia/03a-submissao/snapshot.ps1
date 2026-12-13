$ErrorActionPreference='Stop'
$w=$PSScriptRoot
(Get-Process -Id $PID).PriorityClass='Idle'
$env:TEMP=$env:TMP="$w/temp"
$env:PATH='C:/Users/joaop/.rustup/toolchains/1.98.1-x86_64-pc-windows-msvc/bin;'+$env:PATH
$env:GIT_OPTIONAL_LOCKS='0'
Set-Location $w
$files=@('../PLANO-DESEMPENHO.md','../PROMPT-03A-SUBMISSAO.md','../02-pso-r2/SHA256SUMS.txt','../02-pso-r2/SUITE.md',
    '../02-pso-r2/PARECER-COORDENACAO.md','../baseline-0175fa2/BASELINE.json','../01-cpu/evidence/population.csv',
    '../investigacao-30/CONSOLIDADO-30.md','../investigacao-30/sdk-privado/DECISAO-GDKX.md','../investigacao-30/sdk-privado/INTERVALO.md')
$files+=(Get-ChildItem ../investigacao-30/astra-*.md,../investigacao-30/sdk-privado/0*.md,../01-cpu/evidence/s3-*-calls.csv,../01-cpu-r2/evidence/s3-*-pre.csv).FullName
$x=[ordered]@{time=(Get-Date -Format o);os=[Environment]::OSVersion.VersionString;cpu=(Get-CimInstance Win32_Processor).Name
    git=(git --version);rustc=(rustc -Vv);cargo=(cargo -V);python=(python -V);powershell=$PSVersionTable.PSVersion.ToString()
    entry=(git -C ../02-pso-r2/src log -1 --format='%H %T %D');baseline=(git -C src log -1 --format='%H %T' 0175fa2)
    head=(git -C src log -1 --format='%H %T %D');shallow=(Get-Content src/.git/shallow)
    shader_eol=(git -C src ls-files --eol crates/larp-shader/src/lib.rs)
    upstream_local=@((git -C ../../pesquisa-upstreams/vodka --no-lazy-fetch rev-parse HEAD),(git -C ../../pesquisa-upstreams/clancy --no-lazy-fetch rev-parse HEAD))
    inputs=@($files|ForEach-Object {Get-FileHash -LiteralPath $_ |Select-Object Path,Hash})}
$x | ConvertTo-Json -Depth 5 | Set-Content evidence/snapshot.json -Encoding utf8
