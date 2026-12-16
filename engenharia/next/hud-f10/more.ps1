. "$PSScriptRoot\env.ps1"
$log="$w\logs\suite.log"
$src=Get-Content $log -Raw
$gpu=([regex]::Match($src,'Running unittests [^\r\n]*\(([^()]+larp_gpu-[a-f0-9]+\.exe)\)')).Groups[1].Value
$hle=([regex]::Match($src,'Running unittests [^\r\n]*\(([^()]+larp_hle-[a-f0-9]+\.exe)\)')).Groups[1].Value
if(!(Test-Path $hle) -or !(Test-Path $gpu)){throw 'test binaries missing'}
$env:LARP_NEXT_INI='1'
& $hle --ignored next_ini_round_trip --test-threads=1 --nocapture *> "$w\logs\ini.log"
if($LASTEXITCODE){Get-Content "$w\logs\ini.log" -Tail 14;throw 'ini'}
$env:LARP_HUD_PREVIEW_PAM="$w\logs\preview.pam"
& $gpu hud_raster_has_straight_alpha_and_can_export_preview --test-threads=1 --nocapture *> "$w\logs\hud.log"
if($LASTEXITCODE){throw 'hud'}
& $gpu --ignored read_physical_sensors --test-threads=1 --nocapture *> "$w\logs\sensors.log"
if($LASTEXITCODE){throw 'sensors'}
Get-Content "$w\logs\sensors.log"
