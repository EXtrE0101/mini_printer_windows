@echo off
setlocal enabledelayedexpansion
title WalkPrint Studio Launcher
cd /d "%~dp0"

echo ======================================================
echo           Starting WalkPrint Studio App
echo ======================================================
echo.

set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"

if not exist "!PY_EXE!" (
    for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do (
        if exist "%%D\python.exe" set "PY_EXE=%%D\python.exe"
    )
)

if not exist "!PY_EXE!" (
    where python >nul 2>&1
    if !ERRORLEVEL! EQU 0 set "PY_EXE=python"
)

echo [INFO] Using Python: !PY_EXE!
echo [INFO] Launching WalkPrint Studio GUI...
start "" "!PY_EXE!" app.py

exit /b 0
