param([ValidateSet('s3-plain','s3-tiled','s3-64','s3-128','s3-compact','s3-direct','s3-detile','s3-40','s3-diag','s3-final','s3-rua')][string]$Sample)
$ErrorActionPreference='Stop'
$top='C:\Sant-VI-dev\fase3-20261212\sessoes'
$path=Join-Path (Join-Path $top $Sample) 'cache'
if((Resolve-Path -LiteralPath $path).ProviderPath -cne $path){throw 'scope'}
if(Get-Process -Name vodka,game_scarlett_master -ErrorAction SilentlyContinue){throw 'live'}
python -X utf8 -B "$PSScriptRoot/delta3.py" $Sample
if($LASTEXITCODE){throw 'recovery image missing'}
if((Resolve-Path -LiteralPath $path).ProviderPath -cne $path -or (Get-Item -LiteralPath $path -Force).Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)){throw 'scope'}
if(Get-ChildItem -LiteralPath $path -Recurse -Force -Attributes ReparsePoint){throw 'link'}
if(Get-Process -Name vodka,game_scarlett_master -ErrorAction SilentlyContinue){throw 'live'}
Remove-Item -LiteralPath $path -Recurse -Force
(Get-PSDrive C).Free
