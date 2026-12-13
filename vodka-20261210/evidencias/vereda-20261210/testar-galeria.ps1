$ErrorActionPreference='Stop'
. 'C:\Users\joaop\Projetos\Lancador\galeria.ps1'
$test=Join-Path $PSScriptRoot ('galeria-fixture-' + [guid]::NewGuid().ToString('N'))
$a=Join-Path $test 'A/7952987A/storage'
$b=Join-Path $test 'B/7952987A/storage'
$old=Join-Path $test 'retirada/7952987A/storage'
$missing=Join-Path $test 'nova/7952987A/storage'
foreach($x in $a,$b){[void][IO.Directory]::CreateDirectory($x)}
$name='GA411_1'
foreach($x in $a,$b){[IO.File]::WriteAllText((Join-Path $x $name),'foto de teste')}
$hash=(Get-FileHash -LiteralPath (Join-Path $a $name)).Hash
$cfg=foreach($x in 'A','B','nova'){ @{ambiente=@{LARP_DATA_DIR=(Join-Path $test $x)}} }
ConvertTo-Json -InputObject @($cfg) -Depth 4 | Set-Content -LiteralPath "$test/versoes.json"
@{pastas=@($a,$b,$old);fotos=@{$name=$hash}} | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath "$test/galeria-compartilhada.json"
Sincronizar-Galeria $test
$index=Get-Content -LiteralPath "$test/galeria-compartilhada.json" -Raw | ConvertFrom-Json -AsHashtable
if($old -in $index.pastas -or (Test-Path -LiteralPath $missing) -or $index.fotos[$name] -ne $hash){throw 'Retirada ou instalação ausente interpretada como exclusão'}
Remove-Item -LiteralPath (Join-Path $a $name)
Sincronizar-Galeria $test
if(Test-Path -LiteralPath (Join-Path $b $name)){throw 'Exclusão em galeria presente deixou de propagar'}
[IO.Directory]::Delete($a,$false)
$guard=$false
try { Sincronizar-Galeria $test } catch { $guard=$_.Exception.Message -like 'Galeria ativa ausente:*' }
if(!$guard){throw 'Pasta ativa ausente deixou de disparar o guard'}
'PASS: retirada, galeria nova ausente, exclusão real e pasta ativa ausente'

