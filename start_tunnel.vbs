Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "cmd /c start /B """" ""C:\Users\malak\OneDrive - AL DOUSARI GROUP General Trading and Contracting Co\Desktop\N C R\start_ncr.bat""", 0, False
WScript.Sleep 5000
WshShell.Run "cmd /c start /B """" ssh -o StrictHostKeyChecking=no -o ServerAliveInterval=60 -R 80:localhost:8000 serveo.net", 0, False
WScript.Sleep 10000
Set Http = CreateObject("MSXML2.XMLHTTP")
On Error Resume Next
Http.open "GET", "http://localhost:4040/status", False
Http.send ""
On Error GoTo 0
