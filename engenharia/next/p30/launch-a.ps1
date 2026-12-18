param([string]$tag,[string]$packages)
Start-Process -FilePath pwsh -ArgumentList @('-NoProfile','-File','C:\Sant-VI-dev\p30\test-a.ps1',$tag,$packages) -PassThru -WindowStyle Hidden | Select-Object Id
