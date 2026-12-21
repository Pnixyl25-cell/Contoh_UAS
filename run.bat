@echo off
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 (
  python backend\app.py
) else (
  "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" backend\app.py
)
pause
