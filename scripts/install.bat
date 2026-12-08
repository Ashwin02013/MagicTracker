@echo off
setlocal EnableExtensions
cd /d "%~dp0.."
set "ROOT=%CD%"
set "DESK=%ROOT%\desktop"

rem ---- ask for administrator rights once (needed for the firewall rule) ----
net session >nul 2>nul
if errorlevel 1 (
  echo MagicTracker setup needs permission to allow the app through the firewall.
  echo Click Yes on the next Windows prompt.
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs" >nul 2>nul
  if errorlevel 1 (
    echo Could not ask for administrator rights. Right-click this file and choose Run as administrator.
    pause
  )
  exit /b 0
)

echo.
echo ===== MagicTracker setup =====
echo.

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY call :findpython
if not defined PY goto installpython

:havepython
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if errorlevel 1 goto installpython
%PY% -c "import tkinter" >nul 2>nul
if errorlevel 1 goto installpython
goto pythonok

:findpython
for %%P in ("%LocalAppData%\Programs\Python\Python313\python.exe" "%LocalAppData%\Programs\Python\Python312\python.exe" "%LocalAppData%\Programs\Python\Python311\python.exe" "%ProgramFiles%\Python313\python.exe" "%ProgramFiles%\Python312\python.exe" "%ProgramFiles%\Python311\python.exe") do (
  if not defined PY if exist %%P set PY="%%~P"
)
exit /b 0

:installpython
if defined PYTRIED goto nopython
set "PYTRIED=1"
where winget >nul 2>nul
if errorlevel 1 goto nopython
echo Python 3.11 or newer was not found. Installing Python 3.12 (free, about 100 MB)...
winget install --id Python.Python.3.12 -e --silent --accept-package-agreements --accept-source-agreements
set "PY="
call :findpython
if not defined PY where py >nul 2>nul && set "PY=py -3"
if not defined PY goto nopython
goto havepython

:pythonok
if not exist "%DESK%\.venv\Scripts\python.exe" (
  echo Creating a private Python environment...
  %PY% -m venv "%DESK%\.venv"
  if errorlevel 1 goto fail
)
echo Installing the app's packages (aiohttp, qrcode, Pillow, pystray)...
"%DESK%\.venv\Scripts\python.exe" -m pip install --disable-pip-version-check --upgrade pip >nul
"%DESK%\.venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r "%DESK%\requirements.txt"
if errorlevel 1 goto fail

echo.
echo Allowing MagicTracker through the Windows Firewall on every network (Wi-Fi, hotspot, USB tethering)...
netsh advfirewall firewall delete rule name="MagicTracker" >nul 2>nul
netsh advfirewall firewall add rule name="MagicTracker" dir=in action=allow protocol=TCP localport=8765 profile=any remoteip=LocalSubnet >nul
if errorlevel 1 (echo   Could not add the firewall rule. Windows will ask the first time MagicTracker starts.) else (echo   Done.)

echo.
echo Creating the MagicTracker app icon on your Desktop and in the Start menu...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0create-shortcuts.ps1" -Desk "%DESK%"
if errorlevel 1 echo   Could not create the shortcuts. You can still start MagicTracker with scripts\launch.bat

echo.
echo ===== MagicTracker is installed =====
echo Open it from the MagicTracker icon on your Desktop or the Start menu.
echo Closing its window quits it and disconnects your phone.
echo.
choice /c YN /m "Start MagicTracker now"
if errorlevel 2 goto end
start "" "%DESK%\.venv\Scripts\pythonw.exe" "%DESK%\run_airtrack.pyw"
goto end

:nopython
echo.
echo Python 3.11 or newer could not be installed automatically.
echo Install it free from https://www.python.org/downloads/ (tick "Add python.exe to PATH" and keep tcl/tk selected),
echo then run this setup again.
pause
exit /b 1

:fail
echo.
echo Setup failed. See the messages above.
pause
exit /b 1

:end
exit /b 0
