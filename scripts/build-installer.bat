@echo off
setlocal EnableExtensions
cd /d "%~dp0.."
set "ROOT=%CD%"
set "DESK=%ROOT%\desktop"
set "VPY=%DESK%\.venv\Scripts\python.exe"
set "OUT=%USERPROFILE%\Desktop"
set "WORK=%TEMP%\airtrack-build"

echo.
echo ===== Build the MagicTracker installer - one file to share =====
echo.

if exist "%VPY%" goto havevenv
echo MagicTracker is not set up on this computer yet.
echo Double-click scripts\install.bat first, then run this file again.
pause
exit /b 1

:havevenv
set "VER="
for /f "delims=" %%V in ('"%VPY%" -c "import sys; sys.path.insert(0, r'%DESK%'); import airtrack; print(airtrack.__version__)"') do set "VER=%%V"
if not defined VER set "VER=1.0.0"
echo Version: %VER%

echo.
echo [1/3] Installing the packaging tool - one time, free...
"%VPY%" -m pip install --quiet --disable-pip-version-check pyinstaller
if errorlevel 1 goto fail

echo [2/3] Building MagicTracker.exe - this takes 1 to 3 minutes...
if exist "%WORK%" rmdir /s /q "%WORK%" >nul 2>nul
"%VPY%" -m PyInstaller --noconfirm --clean --onefile --windowed --name MagicTracker ^
  --icon "%DESK%\airtrack\assets\airtrack.ico" ^
  --add-data "%DESK%\airtrack\web;airtrack\web" ^
  --add-data "%DESK%\airtrack\assets;airtrack\assets" ^
  --hidden-import pystray._win32 ^
  --collect-submodules airtrack ^
  --distpath "%WORK%\dist" ^
  --workpath "%WORK%\work" ^
  --specpath "%WORK%" ^
  "%DESK%\run_airtrack.pyw"
if errorlevel 1 goto fail
if not exist "%WORK%\dist\MagicTracker.exe" goto fail

echo.
echo [3/3] Making the installer...
set "ISCC="
call :findiscc
if defined ISCC goto haveiscc
echo Installing Inno Setup - a free installer maker, about 5 MB...
where winget >nul 2>nul
if errorlevel 1 goto noiscc
winget install --id JRSoftware.InnoSetup -e --silent --accept-package-agreements --accept-source-agreements
call :findiscc
if defined ISCC goto haveiscc

:noiscc
echo.
echo Could not find Inno Setup. Install it from https://jrsoftware.org/isdl.php - it is free,
echo then run this file again. Your MagicTracker.exe is already built here:
echo   %WORK%\dist\MagicTracker.exe
pause
exit /b 1

:haveiscc
"%ISCC%" /Q "/DAppVersion=%VER%" "/DSourceExe=%WORK%\dist\MagicTracker.exe" "/DIconFile=%DESK%\airtrack\assets\airtrack.ico" "/DOutDir=%OUT%" "%~dp0installer.iss"
if errorlevel 1 goto fail
if not exist "%OUT%\MagicTracker-Setup-%VER%.exe" goto fail

echo.
echo Done. Your installer is on the Desktop:
echo   %OUT%\MagicTracker-Setup-%VER%.exe
echo.
echo Send that one file to your friend. They double-click it, press Next, and MagicTracker is installed.
echo.
pause
exit /b 0

:findiscc
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
exit /b 0

:fail
echo.
echo The build did not finish. Take a photo of the messages above and send it to Claude.
pause
exit /b 1
