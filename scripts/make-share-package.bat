@echo off
setlocal EnableExtensions
cd /d "%~dp0.."
set "ROOT=%CD%"
for %%I in ("%ROOT%") do set "NAME=%%~nxI"
set "OUT=%USERPROFILE%\Desktop\MagicTracker-for-friends.zip"
if exist "%OUT%" del /q "%OUT%"
echo Packing "%NAME%" for sharing (leaves out your private files)...
tar -a -c -f "%OUT%" --exclude=.venv --exclude=node_modules --exclude=__pycache__ --exclude=.git --exclude=dist --exclude=build -C "%ROOT%\.." "%NAME%"
if errorlevel 1 (
  echo Could not create the zip.
  pause
  exit /b 1
)
echo.
echo Created: %OUT%
echo Send that file to your friend. They unzip it and double-click scripts\install.bat
echo (it installs everything and puts an MagicTracker icon on their Desktop).
echo Your pairing code is NOT included: every computer makes its own.
echo.
pause
