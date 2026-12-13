$d=(Resolve-Path "$PSScriptRoot/../01-cpu").Path
. "$d/env.ps1"
Set-Location $d
$w=$PSScriptRoot
$env:TEMP=$env:TMP="$w/temp"
$bad=@(foreach($s in Get-Content SHA256SUMS.txt){$h,$f=$s -split '  ',2;if((Get-FileHash -LiteralPath $f).Hash -ne $h){$f}})
if($bad){throw "$bad"}; '330 hashes OK'
$c=(Get-Content checks.ps1 -Raw).Replace('. "$PSScriptRoot/env.ps1"','').Replace('$w/target','$d/target')
Invoke-Expression $c
& (Get-Item target/release/deps/larp_hle-*.exe).FullName settings:: firstperson:: --test-threads=1 *> "$w/logs/ui.log"
& (Get-Item target/release/deps/launcher_settings_test-*.exe).FullName --test-threads=1 *> "$w/logs/launcher.log"
foreach($option in 'absent','0','1','on','fold64','invalid'){
 $env:LARP_VIEW_STRIPES=if($option -eq 'absent'){$null}else{$option}
 $wanted=if($option -in '1','on'){'64'}elseif($option -eq 'fold64'){'fold64'}else{'single'}
 & "$d/temp/cpu.exe" $wanted *> "$w/logs/flag-$option.log"
 if($LASTEXITCODE){throw $option}
}
$env:LARP_VIEW_STRIPES=$null
python -B "$w/verify_audit.py"
if($LASTEXITCODE){throw "verify"}
