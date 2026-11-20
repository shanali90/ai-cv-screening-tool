#!/usr/bin/env bash
# Exit immediately if a command exits with a non-zero status
set -euo pipefail

echo "============================================="
echo " Techwave CV Screener — Render Build Script  "
echo "============================================="

# 1. Install Python backend dependencies
echo "[1/3] Installing Python dependencies..."
python -m pip install --upgrade pip
pip install -r backend/requirements.txt

# 2. Check or install Node.js for building the React frontend
echo "[2/3] Checking Node.js environment..."
if ! command -v node &> /dev/null; then
    echo "Node.js not detected on PATH. Installing portable Node.js v20..."
    NODE_VERSION="v20.18.0"
    ARCH="x64"
    NODE_DIST="node-${NODE_VERSION}-linux-${ARCH}"
    curl -fsSL "https://nodejs.org/dist/${NODE_VERSION}/${NODE_DIST}.tar.xz" -o /tmp/node.tar.xz
    tar -xf /tmp/node.tar.xz -C /tmp/
    export PATH="/tmp/${NODE_DIST}/bin:$PATH"
    echo "Portable Node $(node -v) and npm $(npm -v) configured."
else
    echo "Using existing Node $(node -v) and npm $(npm -v)."
fi

# 3. Build React frontend bundle
echo "[3/3] Building frontend production bundle..."
cd frontend
npm ci
npm run build
cd ..

echo "============================================="
echo " Build completed successfully! Ready to run. "
echo "============================================="
