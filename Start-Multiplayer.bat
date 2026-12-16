@echo off
cd /d "%~dp0"
where node >nul 2>nul
if errorlevel 1 (
  echo Install Node.js 22 or newer from https://nodejs.org first.
  pause
  exit /b 1
)
start "" /B cmd /c "timeout /t 1 /nobreak >nul & start http://localhost:3000"
node server.js
pause
