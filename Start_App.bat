@echo off
rem Starts the report-card app on this laptop only, then opens it in the browser.
rem Keep this window open while you use the app. Close it to stop the app.
cd /d "%~dp0"
title Calibration Drift app (keep open)

where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found on this computer. Install Python 3, or start the app on the laptop where it was built.
  pause
  exit /b 1
)

rem Already running? Then just open the browser.
netstat -ano | findstr /r /c:"127.0.0.1:7860 .*LISTENING" >nul
if not errorlevel 1 (
  echo The app is already running. Opening it in the browser...
  start http://127.0.0.1:7860
  exit /b 0
)

echo Starting the app. The browser opens in about 20 seconds...
start "" /b cmd /c "timeout /t 20 /nobreak >nul && start http://127.0.0.1:7860"
python app\app.py
echo.
echo The app stopped. If you see an error above, check the message above.
pause
