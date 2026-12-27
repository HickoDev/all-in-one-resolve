@echo off
setlocal
"%LOCALAPPDATA%\AllInOneResolve\runtime\Scripts\python.exe" -Es -m pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: --upgrade "yt-dlp[default]"
if errorlevel 1 echo Update failed. Check your connection and the All in One setup.
pause
