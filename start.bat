@echo off
title ColorForge Startup
color 0B

echo ============================================================
echo                 COLORFORGE - V5 STARTUP
echo ============================================================
echo.

:: Check Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python not found! Please install Python 3.8+
    pause
    exit /b 1
)

:: Check Node
call npm --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Node.js not found! Please install Node.js
    pause
    exit /b 1
)

echo [!] Cleaning up any previous sessions...
taskkill /F /IM node.exe /T >nul 2>&1
taskkill /F /FI "WINDOWTITLE eq ColorForge_*" /IM cmd.exe /T >nul 2>&1
echo.

echo [1/2] Starting Python Backend (port 5050)...
start /B "ColorForge_Backend" cmd /c "title ColorForge_Backend && cd /d %~dp0backend && python app.py"

timeout /t 3 /nobreak >nul

echo [2/2] Starting React Frontend (port 5173)...
start /B "ColorForge_Frontend" cmd /c "title ColorForge_Frontend && cd /d %~dp0frontend && npm run dev"

echo.
echo [OK] Both servers launched.
timeout /t 2 /nobreak >nul
exit
