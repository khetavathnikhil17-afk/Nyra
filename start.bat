@echo off
echo Starting Nyra...
echo.

echo [1/3] Starting backend on :8000...
start "Nyra Backend" cmd /k "cd /d %~dp0 && python -m uvicorn nyra.main:app --reload --port 8000"

echo [2/3] Starting LiveKit agent...
start "Nyra Agent" cmd /k "cd /d %~dp0 && python agent.py dev"

echo [3/3] Starting frontend on :3000...
start "Nyra Frontend" cmd /k "cd /d %~dp0frontend && pnpm dev"

echo.
echo Nyra is running!
echo   Frontend:  http://localhost:3000
echo   Backend:   http://localhost:8000
echo   Agent:     LiveKit (voice sessions)
echo   API Docs:  http://localhost:8000/docs
echo.
pause
