@echo off
rem Runs the Python tests (and the web tests if Node is installed).
cd /d "%~dp0..\desktop"
if exist ".venv\Scripts\python.exe" (set "PYX=.venv\Scripts\python.exe") else (set "PYX=python")
%PYX% -m unittest discover -s tests -t .
cd /d "%~dp0..\mobile"
where npm >nul 2>nul
if errorlevel 1 goto end
if not exist node_modules call npm install --no-audit --no-fund
call npm test
:end
pause
