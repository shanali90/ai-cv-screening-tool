#!/usr/bin/env bash
# Startup script for the AI CV Screening Tool (Linux / macOS / WSL)
set -e

echo "=================================================================="
echo " TECHWAVE AI CV SCREENER — SYSTEM STARTUP"
echo "=================================================================="

# ── 1. Synced Cloud Directory Advisory ──────────────────────────────────────
CURRENT_DIR="$(pwd)"
if [[ "$CURRENT_DIR" == *"OneDrive"* || "$CURRENT_DIR" == *"Dropbox"* ]]; then
    echo "[!] ADVISORY: Project directory appears to be cloud-synchronized ($CURRENT_DIR)."
    echo "    Cloud file synchronization can cause file locks on SQLite (*.db, *.db-wal)"
    echo "    and disk latency in node_modules. If locks occur, copy to a local directory."
    echo ""
fi

# ── 2. Check Prerequisites ──────────────────────────────────────────────────
echo "[1/5] Checking environment prerequisites..."
if ! command -v python3 &> /dev/null; then
    echo "[X] python3 not found. Please install Python 3.10+."
    exit 1
fi
echo "  * Python: $(python3 --version)"

if ! command -v node &> /dev/null; then
    echo "[X] node not found. Please install Node.js 18+."
    exit 1
fi
echo "  * Node.js: $(node --version)"

# ── 3. Verify .env Configuration ────────────────────────────────────────────
echo "[2/5] Checking configuration (.env)..."
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        cp .env.example .env
        echo "  [!] Created .env from .env.example. Please configure GEMINI_API_KEY."
    else
        echo "[X] Missing .env file. Please create one with GEMINI_API_KEY."
        exit 1
    fi
else
    echo "  * .env configuration found."
fi

# ── 4. Python Virtual Environment ───────────────────────────────────────────
echo "[3/5] Verifying Python virtual environment..."
VENV_PYTHON="backend/.venv/bin/python"

if [ ! -f "$VENV_PYTHON" ]; then
    echo "  * Creating virtual environment in backend/.venv..."
    python3 -m venv backend/.venv
    "$VENV_PYTHON" -m pip install --upgrade pip
    "$VENV_PYTHON" -m pip install -r backend/requirements.txt
else
    echo "  * Backend virtual environment verified."
fi

# ── 5. Database Initialization & Seed ───────────────────────────────────────
echo "[4/5] Initializing database and running schema migrations..."
SEED_EMAIL="${SEED_EMAIL:-hr@techwave.com}"
if [ -z "$SEED_PASSWORD" ]; then
    SEED_PASSWORD=$(python3 -c "import secrets; print(secrets.token_urlsafe(16))" 2>/dev/null || openssl rand -hex 12)
fi
"$VENV_PYTHON" backend/scripts/seed_demo.py --email "$SEED_EMAIL" --password "$SEED_PASSWORD"

# ── 6. Start Application Server ─────────────────────────────────────────────
echo "[5/5] Starting application server..."
echo ""
echo "=================================================================="
echo " SERVER READY AND RUNNING:"
echo "  * Web Application (SPA + API): http://localhost:8000"
echo "  * API Health Endpoint        : http://localhost:8000/api/health"
echo "  * Interactive API Docs       : http://localhost:8000/docs"
echo "  * Recruiter Login Account    : $SEED_EMAIL"
echo "  * Session Password           : $SEED_PASSWORD"
echo "=================================================================="
echo "Press Ctrl+C to stop the server."
echo ""

cd backend
"./.venv/bin/python" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
