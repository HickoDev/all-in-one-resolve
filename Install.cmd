@echo off
setlocal
cd /d "%~dp0"
title All in One setup
where py.exe >nul 2>nul
if errorlevel 1 (
    python.exe -Es -X utf8 setup_windows.py
) else (
    py.exe -3.12 -Es -X utf8 setup_windows.py
)
if errorlevel 1 (
    echo.
    echo Setup did not finish. Use 64-bit Python 3.12 for Windows and check your connection.
    pause
    exit /b 1
)
echo.
echo Open "%LOCALAPPDATA%\AllInOneResolve\All in One.exe" or use Workspace ^> Scripts in DaVinci Resolve.
echo If Resolve is open, restart it after saving your project.
pause
