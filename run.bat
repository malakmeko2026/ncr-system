@echo off
title NCR - Non-Conformance Management System
cd /d "%~dp0"

echo ========================================
echo   NCR - Non-Conformance Management System
echo ========================================
echo.

:: Compile translation files
echo [1/3] Compiling translation files...
"%~dp0venv\Scripts\python.exe" -c "import polib; po=polib.pofile('locale/ar/LC_MESSAGES/django.po'); po.save_as_mofile('locale/ar/LC_MESSAGES/django.mo'); print('  Translated %d messages' %% len(po))" 2>nul
if %errorlevel% neq 0 echo [WARNING] Translation compilation failed - some text may appear in English
echo.

:: Check database
if not exist "%~dp0db.sqlite3" (
    echo [2/3] Database not found - creating...
    "%~dp0venv\Scripts\python.exe" manage.py migrate --run-syncdb 2>nul
    "%~dp0venv\Scripts\python.exe" manage.py createsuperuser --username admin --email admin@example.com --noinput 2>nul
    if exist "%~dp0seed.py" (
        "%~dp0venv\Scripts\python.exe" manage.py seed_ncr
    )
    echo [DONE] Database created successfully
)

echo [2/3] Starting server...
echo.

:: Open browser after 3 seconds
ping 127.0.0.1 -n 3 > nul
start http://localhost:8000/

:: Run server
echo ========================================
echo   الخادم يعمل على: http://localhost:8000
echo   الشبكة المحلية:  http://%MY_IP%:8000
echo   دخول:           admin / admin123
echo   Press Ctrl+C to stop
echo ========================================
echo.

"%~dp0venv\Scripts\python.exe" manage.py runserver 0.0.0.0:8000

pause
