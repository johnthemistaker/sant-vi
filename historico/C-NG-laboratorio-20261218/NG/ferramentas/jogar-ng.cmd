@echo off
pwsh -NoProfile -ExecutionPolicy Bypass -File "%~dp0jogar-ng.ps1" %*
exit /b %errorlevel%
