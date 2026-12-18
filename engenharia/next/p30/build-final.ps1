$ErrorActionPreference='Stop'
Set-Location "$PSScriptRoot\a"
foreach($name in 'release','final-suite'){
 $p=Start-Process -FilePath pwsh -WindowStyle Hidden -ArgumentList @('-NoProfile','-File',"$PSScriptRoot\$name.ps1") -RedirectStandardError "$PSScriptRoot\$name.err" -RedirectStandardOutput "$PSScriptRoot\$name.out" -PassThru
 Write-Output "$name $($p.Id)"
}
