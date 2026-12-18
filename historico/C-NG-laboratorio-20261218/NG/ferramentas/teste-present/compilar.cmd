@echo off
setlocal
if not defined CARGO_TARGET_DIR (
  echo Execute o build pela fila pesada.
  exit /b 1
)
for /f "usebackq delims=" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "NG_SMOKE_VS=%%i"
if not defined NG_SMOKE_VS exit /b 1
call "%NG_SMOKE_VS%\VC\Auxiliary\Build\vcvars64.bat"
if errorlevel 1 exit /b %errorlevel%
if not exist "%CARGO_TARGET_DIR%\ng-present-test\" mkdir "%CARGO_TARGET_DIR%\ng-present-test"
cl /nologo /EHsc /W4 /O2 "%~dp0present-smoke.cpp" /Fo:"%CARGO_TARGET_DIR%\ng-present-test\present-smoke.obj" /Fe:"%CARGO_TARGET_DIR%\ng-present-test\present-smoke.exe" /link /SUBSYSTEM:WINDOWS d3d11.lib dxgi.lib user32.lib shell32.lib
exit /b %errorlevel%
