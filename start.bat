@echo off
title NCR - نظام إدارة
cd /d "%~dp0"

echo ========================================
echo   NCR - نظام إدارة عدم المطابقة
echo ========================================
echo.

:: ترجمة ملفات اللغة
echo [1/3] جاري ترجمة ملفات اللغة...
"%~dp0venv\Scripts\python.exe" -c "import polib; po=polib.pofile('locale/ar/LC_MESSAGES/django.po'); po.save_as_mofile('locale/ar/LC_MESSAGES/django.mo'); print(f'  تم ترجمة {len(po)} رسالة')" 2>nul
if %errorlevel% neq 0 echo [تحذير] فشلت ترجمة ملفات اللغة - قد تظهر بعض النصوص بالإنجليزية
echo.

:: التحقق من وجود قاعدة البيانات
if not exist "%~dp0db.sqlite3" (
    echo [2/3] قاعدة البيانات غير موجودة - جاري إنشائها...
    "%~dp0venv\Scripts\python.exe" manage.py migrate --run-syncdb 2>nul
    "%~dp0venv\Scripts\python.exe" manage.py createsuperuser --username admin --email admin@example.com --noinput 2>nul
    if exist "%~dp0seed.py" (
        "%~dp0venv\Scripts\python.exe" manage.py seed_ncr
    )
    echo [تم] تم إنشاء قاعدة البيانات
)

echo [2/3] بدء تشغيل الخادم...
echo.

:: فتح المتصفح بعد 3 ثواني
ping 127.0.0.1 -n 3 > nul
start http://localhost:8000/

:: تشغيل الخادم
echo ========================================
echo   الخادم يعمل على: http://localhost:8000
echo   اضغط Ctrl+C للإيقاف
echo ========================================
echo.

"%~dp0venv\Scripts\python.exe" manage.py runserver 0.0.0.0:8000

pause
