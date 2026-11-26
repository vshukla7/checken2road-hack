@echo off
title Chicken2Road Autonomous Bot
cd /d "%~dp0"

echo ========================================================
echo   Chicken2Road Zero-Manual-Touch Autonomous Bot
echo ========================================================

set "PY_EXE="

REM Prefer real Python installations before checking PATH (avoids WindowsApps Store stub)
if exist "%LOCALAPPDATA%\Python\bin\python.exe" (
    set "PY_EXE=%LOCALAPPDATA%\Python\bin\python.exe"
) else if exist "%LOCALAPPDATA%\Programs\Python\Python314\python.exe" (
    set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python314\python.exe"
) else if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
) else if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" (
    set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
) else (
    python --version >nul 2>nul
    if %errorlevel% equ 0 (
        set "PY_EXE=python"
    )
)

if "%PY_EXE%"=="" (
    echo [ERROR] Python not found.
    pause
    exit /b 1
)

echo Using Python: "%PY_EXE%"
echo.

"%PY_EXE%" chicken2road_bot.py %*

if %errorlevel% neq 0 (
    echo.
    echo Bot exited with code %errorlevel%.
)

pause
