$late=Get-Item -LiteralPath (Join-Path $root 'Jogar/bin/latewarp/nvngx_latewarp.dll')
$sig=Get-AuthenticodeSignature -LiteralPath $late.FullName
if($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Thumbprint -ne '7B7B0B6697AFB438CF6F65A155F00E86676FB186' -or $late.Length -ne 931952 -or $late.VersionInfo.FileVersion -ne '310,7,0,0' -or (Get-FileHash -LiteralPath $late.FullName).Hash -ne '4CD075C1602458F731480DB39C8C84965FB15C36E77C5ECC3304A6C199A893D2'){throw 'Componente NVIDIA Latewarp nao verificado.'}
