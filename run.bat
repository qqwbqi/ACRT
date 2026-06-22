@echo off
title ACRT Pro v2.0 - Autodesk Cleanup Tool
cd /d "%~dp0"

echo ============================================
echo  ACRT Pro v2.0 - Autodesk Cleanup Tool
echo ============================================
echo.

REM Check admin and auto-elevate if needed
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo Requesting administrator privileges...
    powershell -Command "Start-Process '%~dp0ACRT Pro v2.0.vbs' -WindowStyle Hidden"
    exit /b
)

python main.py
pause
