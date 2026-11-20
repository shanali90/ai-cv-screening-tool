# Local Directory Migration Guide (Moving out of OneDrive)

This guide documents how to move the AI CV Screening application from a cloud-synced folder (such as Microsoft OneDrive) to a dedicated local directory (e.g. `C:\projects\cv-screening`).

---

## Why Migrate out of OneDrive?

Cloud synchronization tools like OneDrive can interfere with developer environments:
1. **SQLite Database Locking**: OneDrive locks `.db`, `.db-wal`, and `.db-shm` files during background sync, causing `sqlite3.OperationalError: database is locked`.
2. **Virtual Environment & Node Modules Sync Conflicts**: Folders with thousands of small files (`.venv/`, `node_modules/`) cause excessive disk I/O, sync conflicts, and permission delays during package installations.

---

## Safe Migration Steps

### Step 1: Clean Copy to Target Directory
Run PowerShell to copy repository source files while excluding runtime virtual environments, node modules, build artifacts, and databases:

```powershell
# Create target directory
New-Item -ItemType Directory -Path "C:\projects\cv-screening" -Force

# Copy source code cleanly (skipping .venv, node_modules, dist, git, and local databases)
robocopy "$PWD" "C:\projects\cv-screening" /E /XD .venv node_modules dist .git __pycache__ .pytest_cache /XF cvscreener.db *.pyc /NFL /NDL /NJH /NJS /nc /ns /np
```

### Step 2: Initialize Local Python Virtual Environment
```powershell
cd C:\projects\cv-screening

# Create clean virtual environment
python -m venv backend\.venv

# Upgrade pip & install backend dependencies
.\backend\.venv\Scripts\python.exe -m pip install --upgrade pip
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

### Step 3: Install Frontend Dependencies & Build Production Bundle
```powershell
cd frontend
npm install
npm run build
cd ..
```

### Step 4: Launch the Application
```powershell
.\start.ps1
```
The server will initialize `cvscreener.db`, run startup schema migrations, seed the initial recruiter user, and serve the application on [http://localhost:8000](http://localhost:8000).
