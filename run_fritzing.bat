@echo off
setlocal
cd /d "%~dp0"
python tools\easy_build.py --run %*
if errorlevel 1 (
    echo.
    echo Build failed. See errors above.
    pause
    exit /b 1
)
