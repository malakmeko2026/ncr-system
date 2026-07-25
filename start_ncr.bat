@echo off
title NCR Server
cd /d "C:\Users\malak\OneDrive - AL DOUSARI GROUP General Trading and Contracting Co\Desktop\N C R"
set USE_SQLITE=true
set USE_SQLSERVER=false

echo ==========================================
echo   NCR System Server
echo ==========================================
echo.

:: Kill any existing process on port 8000
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000"') do taskkill /F /PID %%a >nul 2>&1

:: Start Django server
start /B "" "venv\Scripts\python.exe" manage.py runserver 0.0.0.0:8000 --noreload

:: Wait briefly then verify the server is running
timeout /t 2 /nobreak >nul
netstat -ano | findstr ":8000" >nul
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Failed to start server!
    pause
    exit /b 1
)

echo [OK] Server started on http://0.0.0.0:8000
echo.

:: Get local IP
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /C:"IPv4 Address"') do set "IP=%%a"
set IP=%IP: =%
echo [INFO] Local access: http://%IP%:8000
echo.

echo [INFO] To access from other devices on the same network:
echo        You need to open port 8000 in Windows Firewall.
echo        Run as Administrator:
echo        netsh advfirewall firewall add rule name="NCR" dir=in action=allow protocol=tcp localport=8000
echo.
echo [INFO] OR use an SSH tunnel (no admin needed):
echo        ssh -R 80:localhost:8000 serveo.net
echo        This gives a public URL like https://xxxx.serveousercontent.com
echo.
echo [INFO] OR use ngrok (requires free account):
echo        ngrok http 8000
echo.
echo ==========================================
echo   Press any key to stop the server...
echo ==========================================
pause >nul

:: Kill server on exit
taskkill /F /PID %%a >nul 2>&1
