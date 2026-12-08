@echo off
rem Same as launch.bat but keeps a console open so errors are visible.
cd /d "%~dp0..\desktop"
if not exist ".venv\Scripts\python.exe" (
  echo MagicTracker is not installed yet. Run scripts\install.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m airtrack %*
pause
