$ErrorActionPreference='Stop'
. "$PSScriptRoot\env.ps1"
$logs="$PSScriptRoot\logs"
$root='C:\Sant-VI-dev\Sant-VI-Next'
$manual='C:\Sant-VI-dev\manual-5c6e86d\partida\data'
$control='C:\Sant-VI-dev\Fluxo-01\B'
$game='C:\Users\joaop\Projetos\Sant-VI\gta-6\GTA6.Xbox.v1.0.2.1\game_scarlett_master.exe'
if(!(Test-Path "$root\suporte\build.json")){
 python -I -B -X utf8 scripts/next/package.py --out $root --title $game --data $manual --control $control --release "$env:CARGO_TARGET_DIR\release"
 if($LASTEXITCODE){throw 'package'}
}
$env:NEXT_DRY_ROOT=$root
& "$root\Jogar Sant-VI Next.cmd" --dry-run > "$logs\dry-run.json"
if($LASTEXITCODE){throw 'launcher'}
$x=Get-Content "$logs\dry-run.json" -Raw|ConvertFrom-Json
if ($x.build -ne (git rev-parse HEAD) -or !$x.cold) {throw 'state'}
python -I -B -X utf8 scripts/next/verify.py -v *> "$logs\package-check.log"
if ($LASTEXITCODE){Get-Content "$logs\package-check.log";throw 'dry'}
Get-Content "$logs\package-check.log"
$dump=(Get-ChildItem 'C:\Program Files (x86)\Microsoft Visual Studio\*\*\VC\Tools\MSVC\*\bin\Hostx64\x64\dumpbin.exe'|Select-Object -Last 1).FullName
& $dump /dependents "$root\bin\vodka.exe" > "$logs\imports.txt"
& $dump /exports "$root\bin\vodka.exe" > "$logs\exports.txt"
Get-Content "$logs\exports.txt" | Select-String 'D3D12SDK'
Get-ChildItem $root | Format-Table Name,Length
