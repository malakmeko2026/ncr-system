@echo off
echo Adding firewall rule for Django NCR Server on port 8000...
netsh advfirewall firewall add rule name="Django NCR Server 8000" dir=in action=allow protocol=TCP localport=8000
echo Done! Please try accessing http://192.168.8.218:8000
pause
