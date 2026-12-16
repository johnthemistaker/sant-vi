@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
echo Sant-VI Next - perfil NVIDIA do SantVi.exe
echo Configura somente o perfil do aplicativo. O jogo permanece fechado.
"%~dp0bin\SantVi.exe" nvprofile
set "rc=%errorlevel%"
if "%rc%"=="0" echo Perfil NVIDIA conferido. Pode iniciar o jogo pelo Sant Launcher.
if "%rc%"=="2" echo Clique com o botao direito neste CMD e escolha Executar como administrador.
if not "%rc%"=="0" if not "%rc%"=="2" echo Falha na configuracao. Codigo %rc%.
pause
exit /b %rc%
