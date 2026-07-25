@echo off
chcp 65001 >nul
cd /d "%~dp0"
set USE_SQLITE=true
venv\Scripts\python.exe manage.py test --verbosity 1
pause
