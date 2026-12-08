@echo off
rem Rebuilds the iPhone web app into desktop\airtrack\web (needs Node.js 18+).
rem A pre-built copy is already included, so you only need this after editing mobile\src.
cd /d "%~dp0..\mobile"
where npm >nul 2>nul
if errorlevel 1 (
  echo Node.js is not installed. Get it from https://nodejs.org/ ^(LTS^).
  pause
  exit /b 1
)
call npm install --no-audit --no-fund
if errorlevel 1 goto fail
call npm run build
if errorlevel 1 goto fail
echo.
echo Web app rebuilt into desktop\airtrack\web
pause
exit /b 0
:fail
echo Build failed.
pause
exit /b 1
