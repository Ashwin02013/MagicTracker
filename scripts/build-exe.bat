@echo off
setlocal EnableExtensions
cd /d "%~dp0.."
set "ROOT=%CD%"
set "DESK=%ROOT%\desktop"
set "VPY=%DESK%\.venv\Scripts\python.exe"
set "OUT=%USERPROFILE%\Desktop"

echo.
echo ===== Build MagicTracker.exe (one file you can send to a friend) =====
echo.

if not exist "%VPY%" (
  echo MagicTracker is not set up on this computer yet.
  echo Double-click scripts\install.bat first, then run this file again.
  pause
  exit /b 1
)

echo Installing the packaging tool (one time, free)...
"%VPY%" -m pip install --quiet --disable-pip-version-check pyinstaller
if errorlevel 1 goto fail

echo Building MagicTracker.exe - this takes 1 to 3 minutes...
if exist "%OUT%\MagicTracker.exe" del /f /q "%OUT%\MagicTracker.exe" >nul 2>nul
"%VPY%" -m PyInstaller --noconfirm --clean --onefile --windowed --name MagicTracker ^
  --icon "%DESK%\airtrack\assets\airtrack.ico" ^
  --add-data "%DESK%\airtrack\web;airtrack\web" ^
  --add-data "%DESK%\airtrack\assets;airtrack\assets" ^
  --hidden-import pystray._win32 ^
  --collect-submodules airtrack ^
  --distpath "%OUT%" ^
  --workpath "%TEMP%\airtrack-build" ^
  --specpath "%TEMP%\airtrack-build" ^
  "%DESK%\run_airtrack.pyw"
if errorlevel 1 goto fail

if not exist "%OUT%\MagicTracker.exe" goto fail
echo.
echo Done.  MagicTracker.exe is on your Desktop:
echo   %OUT%\MagicTracker.exe
echo.
echo Send that one file to your friend. They double-click it, press Allow if Windows asks
echo about the network, and scan the QR code with their phone. No install, no Python needed.
echo.
pause
exit /b 0

:fail
echo.
echo The build did not finish. Take a photo of the messages above and send it to Claude.
pause
exit /b 1
