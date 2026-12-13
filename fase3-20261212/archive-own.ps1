param([ValidateSet('sant-control-01','sant-control-02','sant-control-warm','sant-control-rua','s3-tiled','prepare-436f08c','s3-detile2','s3-rua','s3-final','s3-confirm40','s3-replay06','s3-replay07','s3-replay08','s3-replay09','s3-replay10','s3-replay11','s3-replay12','s3-replay13','sant-control-replay07','sant-control-replay08','sant-control-replay09','sant-control-replay10','sant-control-replay11','sant-control-replay12','sant-control-replay13','s3-replay05','s3-replay03','s3-replay04','s3-replay02','s3-replay01')][string]$Name)
$ErrorActionPreference='Stop'
$path=Join-Path (Join-Path 'C:\Sant-VI-dev\fase3-20261212\sessoes' $Name) 'cache'
if((Resolve-Path -LiteralPath $path).ProviderPath -cne $path){throw 'scope'}
python -B -X utf8 "$PSScriptRoot/archive-own.py" $Name
if($LASTEXITCODE){throw 'archive failure'}
if((Resolve-Path -LiteralPath $path).ProviderPath -cne $path -or (Get-Item -LiteralPath $path -Force).Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)){throw 'scope'}
if(Get-ChildItem -LiteralPath $path -Recurse -Force -Attributes ReparsePoint){throw 'link'}
if(Get-Process -Name vodka,game_scarlett_master -ErrorAction SilentlyContinue){throw 'live'}
Remove-Item -LiteralPath $path -Recurse -Force
(Get-PSDrive C).Free




