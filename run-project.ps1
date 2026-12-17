param(
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"

Write-Host "=== SmartCampus AI - Starting Project ===" -ForegroundColor Cyan

# 1. Start PostgreSQL + pgvector container
Write-Host "[1/4] Starting PostgreSQL (pgvector) via Docker..." -ForegroundColor Yellow
Set-Location $RootDir
docker compose up -d db --wait

# 2. Prepare Backend (.env, venv, seed)
Write-Host "[2/4] Preparing FastAPI Backend..." -ForegroundColor Yellow
$EnvFile = Join-Path $BackendDir ".env"
if (-not (Test-Path $EnvFile)) {
    Copy-Item (Join-Path $RootDir ".env.example") $EnvFile
}

$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    python -m venv (Join-Path $BackendDir ".venv")
}
# Always sync dependencies (fast when already satisfied; needed after a git pull)
& $VenvPython -m pip install -q -r (Join-Path $BackendDir "requirements.txt")

Set-Location $BackendDir
# Creates the schema, seeds catalogue + demo accounts + slots, indexes the RAG corpus.
# Use `python -m app.seed --reset` to wipe and rebuild the database.
& $VenvPython -m app.seed

# 3. Prepare Frontend
Write-Host "[3/4] Preparing React Frontend..." -ForegroundColor Yellow
Set-Location $FrontendDir
if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    npm install
}

# 4. Launch Backend & Frontend in separate terminals
Write-Host "[4/4] Launching Backend (:8000) and Frontend (:5173)..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$BackendDir'; .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$FrontendDir'; npm run dev -- --port 5173"

Set-Location $RootDir

Write-Host ""
Write-Host "SmartCampus AI is starting!" -ForegroundColor Green
Write-Host "  Frontend : http://localhost:5173/"
Write-Host "  Backend  : http://127.0.0.1:8000/docs"
Write-Host "  Staff    : http://localhost:5173/#/staff   (admin@smartcampus.tn / Admin123!)"
Write-Host "  Candidat : http://localhost:5173/#/espace  (candidat.demo@smartcampus.tn / Demo123!)"
Write-Host "  Database : localhost:5435 (smartcampus_db)"

if (-not $NoBrowser) {
    Start-Sleep -Seconds 3
    Start-Process "http://localhost:5173/"
}
