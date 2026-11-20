# AI CV Screening Tool

Production-grade AI-powered Candidate CV Screening & Ranking application built for **Techwave Developers**.

---

## Architecture & Tech Stack

- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2 (SQLite locally, Neon PostgreSQL in production via psycopg), Pydantic v2, google-genai SDK, pypdf/pdfplumber, python-docx, reportlab, bcrypt, PyJWT (HS256 in HttpOnly cookie), slowapi (rate limiting), python-dotenv.
- **Frontend:** Node 18+/20+, React 18, Vite, TypeScript, Tailwind CSS, React Router v6, TanStack Query v5, Lucide React icons, Recharts.
- **Single Command:** FastAPI serves the built React frontend (`/dist`) in production; Vite dev server proxies `/api` during development.

---

## Project Structure

```text
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── security.py
│   │   ├── routers/
│   │   │   ├── auth.py
│   │   │   ├── jobs.py
│   │   │   ├── candidates.py
│   │   │   └── export.py
│   │   ├── services/
│   │   │   ├── extractor.py
│   │   │   ├── gemini_service.py
│   │   │   ├── scoring.py
│   │   │   └── prompt.py
│   │   └── tests/
│   │       ├── conftest.py
│   │       ├── test_auth.py
│   │       └── test_jobs.py
│   ├── requirements.txt
│   └── seed.py
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   ├── components/
│   │   ├── hooks/
│   │   ├── lib/
│   │   ├── pages/
│   │   ├── App.tsx
│   │   ├── main.tsx
│   │   └── index.css
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   └── tailwind.config.js
├── docs/
├── sample_cvs/
├── .env.example
├── .gitignore
└── README.md
```

---

## Quickstart Setup

> [!WARNING]
> **Microsoft OneDrive / Cloud Sync Advisory**: If this project is stored inside a OneDrive, Dropbox, or iCloud synced folder, real-time file synchronizers can lock SQLite database files (`cvscreener.db`, `*.db-wal`, `*.db-shm`) and introduce file latency into `node_modules`. If you experience locking issues or EBUSY errors, copy or clone the project directory to an unsynced local path (such as `C:\projects\cv-screening`).

### 1. Automated One-Command Startup

For the fastest setup, use the provided startup script which checks prerequisites, verifies `.env`, runs database migrations, seeds demo data, and boots the application:

- **Windows (PowerShell):**
  ```powershell
  .\start.ps1
  ```
- **Linux / macOS / WSL (Bash):**
  ```bash
  chmod +x start.sh
  ./start.sh
  ```

Once started, the unified application (FastAPI + React SPA) is live at:
- **Application URL:** [http://localhost:8000](http://localhost:8000)
- **API Health Check:** [http://localhost:8000/api/health](http://localhost:8000/api/health)
- **Interactive Swagger Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **Default Seed Recruiter:** Configured dynamically on seed (or set via `SEED_EMAIL` and `SEED_PASSWORD` env vars)

---

### 2. Manual Environment Configuration

Copy the sample environment file to `.env` in the root:

```bash
cp .env.example .env
```

Edit `.env` and configure:
```ini
PORT=8000
APP_BASE_URL=http://localhost:8000
ALLOW_REGISTRATION=false
DEMO_MODE=false
DATABASE_URL=sqlite:///./cvscreener.db
JWT_SECRET=your-secure-random-secret-at-least-32-chars
JWT_EXPIRY_HOURS=8
GEMINI_API_KEY=your-gemini-api-key-here
GEMINI_MODEL=gemini-3-flash-preview
GEMINI_FALLBACK_MODEL=gemini-3.1-flash-lite
MAX_FILE_SIZE_MB=5
MAX_FILES_PER_REQUEST=20
```

---

## Deterministic Scoring Formula & Recommendation Thresholds

Candidate scoring is computed deterministically in Python code:

### Weights (Total 100%)
- **Skills Match (`skills_match`):** `40%` (0.40)
- **Experience Relevance (`experience_relevance`):** `25%` (0.25)
- **Education Fit (`education_fit`):** `10%` (0.10)
- **Overall Relevance (`overall_relevance`):** `15%` (0.15)
- **ML Project Quality (`ml_project_quality`):** `10%` (0.10)

> **Proportional Redistribution:** If the candidate has no ML work or the job is not ML-related, the 10% ML weight is redistributed proportionally across the remaining 90% (weights divided by `0.90`).

### Recommendation Categories & Thresholds
- **Shortlist:** `Final Score >= 75`
- **Maybe:** `Final Score 50 - 74`
- **Reject:** `Final Score < 50`

### 2. Backend Setup

```bash
cd backend
python -m venv venv

# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Seed Demo Data

Seed 2 jobs and 9 candidates with realistic scores, sub-scores, ML projects, and HR overrides:

```bash
python backend/scripts/seed_demo.py --email hr@techwave.com --password "<YOUR_STRONG_PASSWORD>"
```

### 4. Automated Testing & Verification Scripts

- **Run Full Pytest Suite (Security, Scorer, Auth, Isolation):**
  ```bash
  pytest backend -v
  ```

- **Run Automated Test Batch on Sample CVs:**
  ```bash
  python backend/scripts/run_test_batch.py
  ```

- **Run Scoring Consistency & Repeatability Check (5 Iterations):**
  ```bash
  python backend/scripts/consistency_check.py sample_cvs/alice_fullstack_lead.docx
  ```

---

## Running in Development

Run backend and frontend concurrently:

- **Terminal 1 (Backend API):**
  ```bash
  cd backend
  uvicorn app.main:app --reload --port 8000
  ```

- **Terminal 2 (Frontend Hot Reload):**
  ```bash
  cd frontend
  npm run dev
  ```
  Visit: `http://localhost:5173`

---

## Running in Production (Single Command)

Build the React frontend, then start FastAPI to serve both API and frontend bundle:

```bash
cd frontend
npm run build
cd ../backend
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open [http://localhost:8000](http://localhost:8000) in your browser.
