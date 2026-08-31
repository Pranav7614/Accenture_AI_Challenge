@echo off
setlocal enabledelayedexpansion
title ControlPlane.ai Guardrail Server

echo ==========================================================
echo  Starting ControlPlane.ai Guardrail Server...
echo ==========================================================

set "PYTHON_EXE="

:: 1. Check py launcher
where py >nul 2>&1
if %ERRORLEVEL% equ 0 (
    py --version >nul 2>&1
    if !ERRORLEVEL! equ 0 (
        set "PYTHON_EXE=py"
        goto :found
    )
)

:: 3. Check python in PATH
where python >nul 2>&1
if %ERRORLEVEL% equ 0 (
    python --version >nul 2>&1
    if !ERRORLEVEL! equ 0 (
        set "PYTHON_EXE=python"
        goto :found
    )
)

:: 4. Check AppData local programs
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python*") do (
    if exist "%%D\python.exe" (
        set "PYTHON_EXE=%%D\python.exe"
        goto :found
    )
)

:found
if "%PYTHON_EXE%"=="" (
    echo [ERROR] Python was not found on your system.
    echo Please install Python from https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [OK] Using Python: %PYTHON_EXE%
echo [OK] Opening Server on http://127.0.0.1:8000
echo.
"%PYTHON_EXE%" backend\server.py
pause
