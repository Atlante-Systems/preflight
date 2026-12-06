@echo off
REM Double-click launcher for Windows. Opens the Preflight graphical interface.
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel% EQU 0 (
    py -3 -m preflight gui
    goto :done
)

where python >nul 2>nul
if %errorlevel% EQU 0 (
    python -m preflight gui
    goto :done
)

echo.
echo Python 3.10 or newer is required but was not found on PATH.
echo Install it from https://www.python.org/downloads/ and tick "Add Python to PATH".
echo.
pause
exit /b 1

:done
