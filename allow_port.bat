@echo off
title NCR Server - Firewall Rule
echo ================================
echo   فتح منفذ NCR على جدار الحماية
echo ================================
echo.

netsh advfirewall firewall add rule name="NCR Server 8000" dir=in action=allow protocol=TCP localport=8000
if %errorlevel%==0 (
    echo [OK] تم فتح المنفذ 8000 بنجاح
    echo.
    echo الآن شغّل السيرفر وادخل من الأجهزة الأخرى:
    echo   http://192.168.10.36:8000
) else (
    echo [خطأ] يجب تشغيل الملف كمسؤول (Run as administrator)
    echo.
    echo أضغط كليك يمين ^> Run as administrator
)

echo.
pause
