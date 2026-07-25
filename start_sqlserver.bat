@echo off
title NCR - Start SQL Server
echo ==========================
echo   تشغيل SQL Server
echo ==========================
echo.
echo [1/2] تشغيل SQL Server...
net start "MSSQL$SQLEXPRESS"
if %errorlevel% equ 2 (
    echo [OK] SQL Server شغال بالفعل
) else if %errorlevel% equ 0 (
    echo [OK] تم تشغيل SQL Server
) else (
    echo [!] فشل - شغّل الملف كمسؤول
    pause
    exit /b 1
)

echo [2/2] تشغيل SQL Browser...
net start "SQLBrowser" >nul 2>&1

echo.
echo SQL Server يعمل على: localhost\SQLEXPRESS
echo.
echo شغّل الآن: python manage.py migrate
echo.
pause
