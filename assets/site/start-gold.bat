@echo off
cd /d "%~dp0"
echo Starting local server ... the browser will open in 2 seconds.
start "" cmd /c "timeout /t 2 >nul & start http://127.0.0.1:8777/dream-gold.html"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0serve.ps1" -Port 8777
pause
