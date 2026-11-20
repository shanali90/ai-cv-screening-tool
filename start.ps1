<#
.SYNOPSIS
    Startup script for the AI CV Screening Tool (Windows PowerShell).
.DESCRIPTION
    Checks prerequisites, initializes the virtual environment, verifies .env,
    runs database migrations/seed, and starts the unified application server.
#>

$ErrorActionPreference = "Stop"

Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host " TECHWAVE AI CV SCREENER — SYSTEM STARTUP" -ForegroundColor Cyan
Write-Host "==================================================================" -ForegroundColor Cyan

# ── 1. OneDrive Advisory ───────────────────────────────────────────────────
$CurrentPath = (Get-Location).Path
if ($CurrentPath -like "*OneDrive*") {
    Write-Host "[!] ADVISORY: Project is located inside Microsoft OneDrive ($CurrentPath)." -ForegroundColor Yellow
    Write-Host "    OneDrive real-time synchronization can lock SQLite files (*.db, *.db-wal)" -ForegroundColor Yellow
    Write-Host "    and cause disk latency in node_modules. If locking errors occur, consider" -ForegroundColor Yellow
    Write-Host "    cloning to a non-synced directory (e.g. C:\projects\cv-screening)." -ForegroundColor Yellow
    Write-Host ""
}

# ── 2. Check Prerequisites ─────────────────────────────────────────────────
Write-Host "[1/5] Checking environment prerequisites..." -ForegroundColor White

# Check Python
try {
    $pythonVersionOutput = & python --version 2>&1
    Write-Host "  * Python: $pythonVersionOutput" -ForegroundColor Gray
} catch {
    Write-Host "  [X] Python not found on PATH. Please install Python 3.10+." -ForegroundColor Red
    exit 1
}

# Check Node
try {
    $nodeVersionOutput = & node --version 2>&1
    Write-Host "  * Node.js: $nodeVersionOutput" -ForegroundColor Gray
} catch {
    Write-Host "  [X] Node.js not found on PATH. Please install Node 18+." -ForegroundColor Red
    exit 1
}

# ── 3. Verify .env Configuration ───────────────────────────────────────────
Write-Host "[2/5] Checking configuration (.env)..." -ForegroundColor White
if (-not (Test-Path ".env")) {
    if (Test-Path ".env.example") {
        Copy-Item ".env.example" ".env"
        Write-Host "  [!] Created .env from .env.example. Please review your GEMINI_API_KEY." -ForegroundColor Yellow
    } else {
        Write-Host "  [X] Missing .env file. Please create one with GEMINI_API_KEY and JWT_SECRET." -ForegroundColor Red
        exit 1
    }
} else {
    Write-Host "  * .env configuration found." -ForegroundColor Gray
}

# ── 4. Python Virtual Environment ──────────────────────────────────────────
Write-Host "[3/5] Verifying Python virtual environment..." -ForegroundColor White
$VenvPython = "backend\.venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "  * Creating virtual environment in backend\.venv..." -ForegroundColor Gray
    & python -m venv backend\.venv
    Write-Host "  * Installing backend dependencies..." -ForegroundColor Gray
    & $VenvPython -m pip install --upgrade pip
    & $VenvPython -m pip install -r backend\requirements.txt
} else {
    Write-Host "  * Backend virtual environment verified." -ForegroundColor Gray
}

# ── 5. Database Initialization & Seed ──────────────────────────────────────
Write-Host "[4/5] Initializing database and running schema migrations..." -ForegroundColor White
if (-not $env:SEED_PASSWORD) {
    # Generate dynamic random password if not provided via environment
    $env:SEED_PASSWORD = -join ((65..90) + (97..122) + (48..57) + 33, 64, 35, 36 | Get-Random -Count 16 | ForEach-Object {[char]$_})
}
$seedEmail = if ($env:SEED_EMAIL) { $env:SEED_EMAIL } else { "hr@techwave.com" }
$seedPassword = $env:SEED_PASSWORD
& $VenvPython backend\scripts\seed_demo.py --email $seedEmail --password $seedPassword

# ── 6. Start Application Server ────────────────────────────────────────────
Write-Host "[5/5] Starting application server..." -ForegroundColor Green
Write-Host ""
Write-Host "==================================================================" -ForegroundColor Green
Write-Host " SERVER READY AND RUNNING:" -ForegroundColor Green
Write-Host "  * Web Application (SPA + API): http://localhost:8000" -ForegroundColor Cyan
Write-Host "  * API Health Endpoint        : http://localhost:8000/api/health" -ForegroundColor Cyan
Write-Host "  * Interactive API Docs       : http://localhost:8000/docs" -ForegroundColor Cyan
Write-Host "  * Recruiter Login Account    : $seedEmail" -ForegroundColor Yellow
Write-Host "  * Session Password           : $seedPassword" -ForegroundColor Yellow
Write-Host "==================================================================" -ForegroundColor Green
Write-Host "Press Ctrl+C to stop the server." -ForegroundColor Gray
Write-Host ""

Set-Location backend
& ".\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
