@echo off
title VoltForge Local Launcher
echo ===================================================
echo   VoltForge - Localhost Phase 1 Startup (Windows)
echo ===================================================
echo.
echo Starting FastAPI Backend on http://127.0.0.1:8000 ...
start "VoltForge Backend (8000)" cmd /k "cd /d "%~dp0backend" && call .venv\Scripts\activate.bat && uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"

timeout /t 2 /nobreak >nul

echo Starting React Vite Frontend on http://localhost:5173 ...
start "VoltForge Frontend (5173)" cmd /k "cd /d "%~dp0frontend" && npm run dev"

echo.
echo Both services are starting in separate windows:
echo   Frontend UI: http://localhost:5173
echo   Backend API: http://127.0.0.1:8000
echo   API Docs:    http://127.0.0.1:8000/docs
echo.
echo Close those two terminal windows to stop VoltForge.
pause
