@echo off
cd /d "%~dp0..\desktop"
if not exist ".venv\Scripts\pythonw.exe" (
  echo MagicTracker is not installed yet. Run scripts\install.bat first.
  pause
  exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" run_airtrack.pyw %*
