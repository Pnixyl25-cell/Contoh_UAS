@echo off
setlocal
cd /d "%~dp0"

py -3 -m PyInstaller --version >nul 2>nul
if errorlevel 1 (
  py -3 -m pip install pyinstaller
  if errorlevel 1 exit /b 1
)

py -3 -m PyInstaller --noconfirm --clean --onefile --workpath "%TEMP%\MurahMurihMart-build" --specpath "%TEMP%\MurahMurihMart-build" --name MurahMurihMart --add-data "%~dp0static;static" --add-data "%~dp0data\products.csv;data" "%~dp0desktop.py"
if errorlevel 1 exit /b 1

echo.
echo Berhasil dibuat: dist\MurahMurihMart.exe
pause
