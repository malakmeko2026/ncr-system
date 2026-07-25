Set UAC = CreateObject("Shell.Application")
UAC.ShellExecute "net", "start MSSQL$SQLEXPRESS", "", "runas", 1
WScript.Sleep 3000
UAC.ShellExecute "net", "start SQLBrowser", "", "runas", 1
