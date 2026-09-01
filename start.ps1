Write-Host "Starting Nyra..." -ForegroundColor Cyan

$root = $PSScriptRoot

# Start backend
Write-Host "[1/3] Starting backend on :8000..." -ForegroundColor Yellow
$backend = Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root'; python -m uvicorn nyra.main:app --reload --port 8000" -PassThru

# Start LiveKit agent
Write-Host "[2/3] Starting LiveKit agent..." -ForegroundColor Yellow
$agent = Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root'; python agent.py dev" -PassThru

# Start frontend
Write-Host "[3/3] Starting frontend on :3000..." -ForegroundColor Yellow
$frontend = Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\frontend'; pnpm dev" -PassThru

Write-Host ""
Write-Host "Nyra is running!" -ForegroundColor Green
Write-Host "  Frontend:  http://localhost:3000"
Write-Host "  Backend:   http://localhost:8000"
Write-Host "  Agent:     LiveKit (voice sessions)"
Write-Host "  API Docs:  http://localhost:8000/docs"
Write-Host ""
Write-Host "Press Ctrl+C in either window to stop." -ForegroundColor DarkGray

# Keep script alive until user closes it
try {
    while ($true) { Start-Sleep -Seconds 5 }
} finally {
    Write-Host "Shutting down..." -ForegroundColor Yellow
    Stop-Process -Id $backend.Id -Force -ErrorAction SilentlyContinue
    Stop-Process -Id $agent.Id -Force -ErrorAction SilentlyContinue
    Stop-Process -Id $frontend.Id -Force -ErrorAction SilentlyContinue
}
