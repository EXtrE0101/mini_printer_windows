@echo off
title Python Auto-Installer for WalkPrint
cd /d "%~dp0"

echo ============================================================
echo         Automatic Python Installer for Windows
echo ============================================================
echo.
echo [1/3] Downloading official Python 3.11 from python.org...
curl.exe -L -o "%TEMP%\python_setup.exe" "https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe"

if not exist "%TEMP%\python_setup.exe" (
    echo [ERROR] Download failed. Please check internet connection.
    pause
    exit /b 1
)

echo [2/3] Installing Python silently (adding to PATH)...
start /wait "" "%TEMP%\python_setup.exe" /quiet InstallAllUsers=0 PrependPath=1 Include_pip=1 Include_tcltk=1 Include_test=0
del "%TEMP%\python_setup.exe" >nul 2>&1

echo [3/3] Python installation finished!
echo.
echo Now starting WalkPrint Studio...
timeout /t 2 >nul
call run.bat
