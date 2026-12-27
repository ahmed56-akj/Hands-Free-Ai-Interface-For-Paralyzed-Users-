@echo off
cd /d "%~dp0"
title SecureGaze AI

set "PYTHON_EXE=%~dp0venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" (
    set "PYTHON_EXE=python"
)

echo ===================================================
echo               Starting SecureGaze AI
echo ===================================================
"%PYTHON_EXE%" main.py

if errorlevel 1 (
    echo.
    echo [ERROR] SecureGaze exited with an error.
    pause
)
