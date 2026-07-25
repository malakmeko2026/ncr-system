Start-Service -Name "MSSQL$SQLEXPRESS" -ErrorAction Stop
Start-Service -Name "SQLBrowser" -ErrorAction SilentlyContinue
Write-Host "[OK] SQL Server started - localhost\SQLEXPRESS"
Read-Host "Press Enter to exit"
