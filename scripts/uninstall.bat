@echo off
setlocal EnableExtensions
cd /d "%~dp0.."
set "DESK=%CD%\desktop"

net session >nul 2>nul
if errorlevel 1 (
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs" >nul 2>nul
  exit /b 0
)

echo.
echo ===== Remove MagicTracker from this computer =====
echo.
taskkill /f /im pythonw.exe /fi "WINDOWTITLE eq MagicTracker" >nul 2>nul
netsh advfirewall firewall delete rule name="MagicTracker" >nul 2>nul
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v MagicTracker /f >nul 2>nul
powershell -NoProfile -Command "foreach($d in @([Environment]::GetFolderPath('Desktop'),[Environment]::GetFolderPath('Programs'))){ Remove-Item (Join-Path $d 'MagicTracker.lnk') -ErrorAction SilentlyContinue }"
if exist "%DESK%\.venv" rmdir /s /q "%DESK%\.venv"
echo Removed: shortcuts, start-with-Windows entry, firewall rule and the private Python environment.
echo Your pairing settings are kept in %%APPDATA%%\MagicTracker. Delete that folder to forget all paired phones.
echo You can now delete this MagicTracker folder.
echo.
pause
