$ErrorActionPreference='Stop'
. "$PSScriptRoot\env.ps1"
$dir='C:\Sant-VI-dev\Next-build\cap-video'
Set-Location $dir
$env:TMP=$env:TEMP="$dir\temp"
$env:LARP_NVPROFILE_READONLY='1'
$env:LARP_DLSS_PATH="$dir\bin\dlss"
$env:LARP_XESS_PATH="$dir\bin\xess"
$env:LARP_STREAMLINE_DIR="$dir\bin\streamline"
$env:LARP_DATA_DIR="$dir\data"
$env:LARP_CACHE_DIR="$dir\cache"
$exe=Get-ChildItem "$env:CARGO_TARGET_DIR\debug\deps\larp_gpu-*.exe"|Sort-Object LastWriteTime -Descending|Select-Object -First 1
$env:LARP_XESS_FG="2";$env:LARP_FRAME_GENERATOR="xess";$env:LARP_FRAME_GENERATION="2x";$env:LARP_FRAME_WARP="on";$env:LARP_FRAME_WARP_WITH_FG="1";$env:LARP_RR="on";$env:LARP_UPSCALER="dlss";foreach($case in 'video_ngx_caps','video_intel_caps'){
 if(Get-Process -Name MiniXS,Vereda,vodka,game_scarlett_master -ErrorAction Ignore){throw 'PC ocupado'}
 & $exe.FullName --ignored $case --nocapture *> "$PSScriptRoot\$case.log"
 $code=$LASTEXITCODE
 Get-Content "$PSScriptRoot\$case.log" -Tail 16
 if($code){Write-Warning "$case codigo $code"}
}


