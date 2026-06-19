@echo off
cd /d "%~dp0"
taskkill /f /im python.exe >nul 2>&1
timeout /t 1 /nobreak >nul
"C:\Users\hello\AppData\Local\Programs\Python\Python314\python.exe" launcher.py
echo.
pause

