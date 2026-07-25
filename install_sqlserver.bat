@echo off
title NCR - SQL Server Express Installation
color 1F
echo ============================================
echo    تثبيت SQL Server Express 2022
echo    NCR System Setup
echo ============================================
echo.

:: Check admin rights
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo [!] تشغيل كمسؤول - Right-click ^> Run as administrator
    pause
    exit /b 1
)

echo [1/4] جاري تثبيت SQL Server Express...
echo      (قد يستغرق 10-15 دقيقة)
echo.

start /wait "" "%~dp0SQL2022-SSEI-Expr.exe" /Action=Install /InstanceName=SQLNCR /Features=SQLEngine /SecurityMode=SQL /SAPWD="admin123" /SQLSVCACCOUNT="NT Service\MSSQL$SQLNCR" /SQLSYSADMINACCOUNTS="BUILTIN\ADMINISTRATORS" /TCPEnabled=1 /IACCEPTSQLSERVERLICETERMS /QS

echo.
echo [2/4] إعداد TCP/IP على المنفذ 1433...
reg add "HKLM\SOFTWARE\Microsoft\Microsoft SQL Server\MSSQL16.SQLNCR\MSSQLServer\SuperSocketNetLib\Tcp\IPAll" /v TcpPort /t REG_SZ /d 1433 /f >nul 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Microsoft SQL Server\MSSQL16.SQLNCR\MSSQLServer\SuperSocketNetLib\Tcp\IPAll" /v TcpDynamicPorts /t REG_SZ /d "" /f >nul 2>&1

echo.
echo [3/4] فتح المنفذ 1433 في جدار الحماية...
netsh advfirewall firewall add rule name="SQL Server 1433" dir=in action=allow protocol=TCP localport=1433 >nul 2>&1

echo.
echo [4/4] إعادة تشغيل SQL Server...
net stop MSSQL$SQLNCR >nul 2>&1
net start MSSQL$SQLNCR >nul 2>&1

echo.
echo ============================================
echo   تم التثبيت!
echo.
echo   Server: localhost\SQLNCR
echo   Port:   1433
echo   User:   sa
echo   Pass:   admin123
echo.
echo   أشغل الأمر التالي لإنشاء قاعدة البيانات:
echo     python manage.py migrate
echo.
echo   أو يدوياً:
echo     sqlcmd -S localhost\SQLNCR -U sa -P admin123 -Q "CREATE DATABASE NCR_DB"
echo ============================================
pause
