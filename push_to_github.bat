@echo off
setlocal
cd /d "%~dp0"
set "GIT_EXE=%LOCALAPPDATA%\Programs\MinGit\cmd\git.exe"

if not exist "%GIT_EXE%" (
    echo [ERROR] Git not found at %GIT_EXE%
    pause
    exit /b 1
)

echo [*] Staging all files...
"%GIT_EXE%" add -A

echo [*] Committing changes...
"%GIT_EXE%" commit -m "Update WalkPrint Studio for Windows"

echo [*] Pushing to GitHub (git@github.com:EXtrE0101/mini_printer_windows.git)...
"%GIT_EXE%" push -u origin main

if %errorlevel% neq 0 (
    echo.
    echo [!] If push failed due to permission/SSH, make sure you have added your SSH key:
    echo     https://github.com/settings/ssh/new
    echo.
) else (
    echo.
    echo [+] Successfully pushed to GitHub!
)

pause
