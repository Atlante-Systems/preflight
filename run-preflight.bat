@echo off
REM Double-click launcher for Windows. Runs Preflight and opens the report.
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel% EQU 0 (
    py -3 -m preflight check -o "%~dp0report.md"
    goto :done
)

where python >nul 2>nul
if %errorlevel% EQU 0 (
    python -m preflight check -o "%~dp0report.md"
    goto :done
)

echo.
echo Python 3.10 or newer is required but was not found on PATH.
echo Install it from https://www.python.org/downloads/ and tick "Add Python to PATH".
echo.
pause
exit /b 1

:done
echo.
echo Report saved to: %~dp0report.md
echo Opening it in Notepad...
start "" notepad "%~dp0report.md"
echo.
echo You can close this window when you are done.
pause
