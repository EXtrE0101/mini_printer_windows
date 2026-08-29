@echo off
setlocal
set "CMD=%*"
if "%~1"=="-Command" (
    for /f "tokens=1,* delims= " %%a in ("%*") do set "CMD=%%b"
)
cmd.exe /c %CMD%
