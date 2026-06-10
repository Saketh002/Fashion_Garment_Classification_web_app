@echo off
title Fashion Garment Classification App

set ROOT=%~dp0

echo ============================================
echo   Fashion Garment Classification App
echo ============================================
echo.

REM Verify .env exists
if not exist "%ROOT%.env" (
    echo [ERROR] .env not found.
    echo Copy .env.example to .env and add your OPENAI_API_KEY.
    echo.
    pause
    exit /b 1
)

REM Install frontend deps on first run
if not exist "%ROOT%app\frontend\node_modules" (
    echo [SETUP] Installing frontend dependencies ^(first run only^)...
    cd /d "%ROOT%app\frontend"
    call npm install
    if errorlevel 1 (
        echo [ERROR] npm install failed. Make sure Node.js is installed.
        pause
        exit /b 1
    )
    cd /d "%ROOT%"
)

REM Start backend
echo [START] Backend  ^> http://localhost:8000
start "Backend" cmd /k "cd /d "%ROOT%app\backend" && "%ROOT%.venv\Scripts\activate.bat" && uvicorn main:app --reload --port 8000"

REM Small delay so backend can bind the port before frontend starts
timeout /t 2 /nobreak >nul

REM Start frontend
echo [START] Frontend ^> http://localhost:5173
start "Frontend" cmd /k "cd /d "%ROOT%app\frontend" && npm run dev"

echo.
echo ============================================
echo   Backend:   http://localhost:8000
echo   Frontend:  http://localhost:5173
echo   API Docs:  http://localhost:8000/docs
echo ============================================
echo.
echo Both servers are running in separate windows.
echo Close those windows to stop the app.
echo.
pause
