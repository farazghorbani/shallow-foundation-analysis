@echo off
setlocal EnableExtensions EnableDelayedExpansion

REM ============================================================================
REM  AFE05 Shallow Foundation Bearing Capacity & Settlement Suite
REM  Turnkey Windows Launcher (Double-click to setup and run in browser)
REM ============================================================================

cd /d "%~dp0"
title AFE05 Shallow Foundations Analyzer

echo ============================================================================
echo  AFE05 Shallow Foundation Bearing Capacity ^& Settlement Suite
echo ============================================================================
echo.

REM --- 1. Locate Python 3.10+ interpreter (prefer py -3, fallback to python) ---
set "PY_CMD="
where py >nul 2>&1
if %errorlevel%==0 (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
    if !errorlevel!==0 set "PY_CMD=py -3"
)

if not defined PY_CMD (
    where python >nul 2>&1
    if %errorlevel%==0 (
        python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
        if !errorlevel!==0 set "PY_CMD=python"
    )
)

if not defined PY_CMD (
    echo [ERROR] Python 3.10 or newer was not found on this machine.
    echo.
    echo Please install Python 3.10+ from https://www.python.org/downloads/
    echo IMPORTANT: Check "Add Python to PATH" during installation, then re-run Run_App.bat.
    echo.
    pause
    exit /b 1
)

echo [1/3] Using Python interpreter: %PY_CMD%

REM --- 2. Create local .venv on first run ---
set "VENV_PY=.venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
    echo [2/3] Creating local virtual environment in .venv ...
    %PY_CMD% -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment in .venv.
        pause
        exit /b 1
    )
) else (
    echo [2/3] Found existing .venv environment.
)

REM --- 3. Install dependencies only if missing ---
"%VENV_PY%" -c "import numpy, scipy, matplotlib, pandas, streamlit" >nul 2>&1
if errorlevel 1 (
    echo [3/3] Installing required packages from requirements.txt ^(first run only^)...
    "%VENV_PY%" -m pip install --upgrade pip >nul 2>&1
    "%VENV_PY%" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo [ERROR] Package installation failed. Check your internet connection or pip configuration.
        pause
        exit /b 1
    )
) else (
    echo [3/3] All runtime dependencies are already installed.
)

REM --- 4. Pick 8501 if free, otherwise select an available port ---
set "APP_PORT=8501"
for /f "usebackq delims=" %%P in (`"%VENV_PY%" -c "import socket; s=socket.socket(); r=s.connect_ex(('127.0.0.1',8501)); s.close(); s2=socket.socket(); s2.bind(('127.0.0.1',0)); free=s2.getsockname()[1]; s2.close(); print(8501 if r!=0 else free)"`) do set "APP_PORT=%%P"

echo.
echo Launching Streamlit GUI on http://localhost:%APP_PORT% ...
echo Press Ctrl+C in this window to stop the application.
echo.

"%VENV_PY%" -m streamlit run app.py --server.port %APP_PORT%
if errorlevel 1 (
    echo.
    echo [ERROR] Streamlit exited unexpectedly. See message above.
    pause
    exit /b 1
)

endlocal
