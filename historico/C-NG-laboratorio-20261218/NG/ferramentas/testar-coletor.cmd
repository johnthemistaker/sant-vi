@echo off
pwsh -NoProfile -ExecutionPolicy Bypass -File "%~dp0testar-coletor.ps1" %*
exit /b %errorlevel%
