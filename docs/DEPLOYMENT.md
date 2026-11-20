# Deployment Guide: Free Cloud Hosting on Render & Neon

This guide provides click-by-click instructions for deploying the **Techwave AI CV Screener** to the cloud completely free using:
- **Render**: Free Web Service (serves both FastAPI backend and React frontend SPA)
- **Neon**: Free Serverless PostgreSQL Database (with connection pooling and automatic SSL)
- **Google Gemini API**: Free tier for candidate screening and scoring
- **UptimeRobot**: Free 5-minute HTTP ping to keep the Render service warm without waking Neon

---

## 1. Architecture & Deployment Model

```
                    ┌────────────────────────────┐
                    │        Web Browser         │
                    └─────────────┬──────────────┘
                                  │ HTTPS
                                  ▼
                    ┌────────────────────────────┐
                    │    Render Web Service      │
                    │  (uvicorn on 0.0.0.0:$PORT)│
                    ├─────────────┬──────────────┤
                    │   React     │   FastAPI    │
                    │    SPA      │   Backend    │
                    │(/dist/*)    │  (/api/*)    │
                    └──────┬──────┴───────┬──────┘
                           │              │
          ┌────────────────┘              └────────────────┐
          ▼                                                ▼
┌───────────────────────────┐                    ┌───────────────────────────┐
│     Neon PostgreSQL       │                    │    Google Gemini API      │
│ (ep-xyz.aws.neon.tech:5432│                    │  (gemini-3-flash-preview  │
│      sslmode=require)     │                    │ w/ gemini-3.1-flash-lite) │
└───────────────────────────┘                    └───────────────────────────┘
```

The application is structured as a unified service:
1. **Frontend**: Built with Vite and React into `frontend/dist`.
2. **Backend**: FastAPI mounts `frontend/dist` and serves both the API endpoints (`/api/*`) and the SPA catch-all (`/*`).
3. **Database**: PostgreSQL on Neon using the modern `psycopg` (v3) driver with `sslmode=require`, `pool_pre_ping=True`, and `pool_recycle=300`.
4. **Health Check**: `GET /api/health` returns `{"status":"ok"}` immediately without querying the database or Gemini, allowing keep-alive pings without exhausting Neon compute minutes.

---

## 2. Step 1: Create Free Neon PostgreSQL Database

1. Navigate to [https://neon.tech](https://neon.tech) and sign up or log in.
2. Click **Create Project**:
   - **Project name**: `techwave-cv-screener` (or any preferred name)
   - **Postgres version**: `16` (or latest default)
   - **Region**: Choose the region closest to your target audience (e.g., `US East (Ohio)` or `EU Central (Frankfurt)`).
3. Once the project is created, the dashboard displays your connection details.
4. Locate the **Connection Details** card on your dashboard:
   - Select role: `neondb_owner`
   - Select database: `neondb`
   - Select connection type: **Connection string**
   - Toggle **Pooled connection** (optional, standard direct string works with our built-in pool recycling).
5. Copy the connection string. It will look like this:
   ```text
   postgres://<username>:<password>@ep-cool-sample-123456.us-east-2.aws.neon.tech/neondb?sslmode=require
   ```
   > [!IMPORTANT]
   > The application automatically converts `postgres://` or `postgresql://` to `postgresql+psycopg://` and ensures `sslmode=require` is present. You do not need to modify the Neon connection string manually.

---

## 3. Step 2: Prepare GitHub Repository

Ensure your local repository is pushed to a private or public GitHub repository.

1. Verify that sensitive files are ignored:
   ```bash
   git status
   ```
   Confirm that `.env`, `backend/.env`, `*.db`, `uploads/`, `backend/.venv/`, and `node_modules/` are untracked.
2. Commit your deployment configurations:
   ```bash
   git add render.yaml Dockerfile .dockerignore render-build.sh backend/ frontend/ docs/
   git commit -m "chore: configure Render and Neon cloud deployment"
   git push origin main
   ```

---

## 4. Step 3: Deploy to Render

Render offers two deployment options: **Docker Runtime (Recommended)** and **Native Python Runtime**.

### Option A: Docker Runtime (Recommended & Most Reliable)

Because the project contains both a React frontend and a Python backend, the included multi-stage `Dockerfile` handles installing Node 20, building the static assets, and packaging the Python 3.11 environment in one reproducible container.

1. Log in to [https://render.com](https://render.com).
2. Click **New +** in the top navigation bar and select **Web Service**.
3. Choose **Build and deploy from a Git repository** and connect your GitHub repo.
4. Fill in the service configuration:
   - **Name**: `cv-screener`
   - **Region**: Choose the same region as your Neon database to minimize network latency (e.g., `Ohio (US East)`).
   - **Branch**: `main`
   - **Runtime**: `Docker`
   - **Instance Type**: `Free`
5. Click **Advanced**:
   - **Health Check Path**: `/api/health`
   - **Auto-Deploy**: `Yes`
6. Scroll to **Environment Variables** (see Section 5 below) and add each variable.
7. Click **Create Web Service**.

### Choosing the Best Region (Render + Neon Pairing)

To minimize latency and prevent network round-trip overhead on database queries, select the Render region that matches your Neon database region. Check your Neon project settings or connection host (`ep-xyz.<region>.aws.neon.tech`):

| Neon Database Region | Render Service Region | `render.yaml` `region:` value |
| :--- | :--- | :--- |
| **US West (Oregon) / `us-west-2`** | Oregon (US West) | `oregon` |
| **US East (Ohio) / `us-east-2`** | Ohio (US East) | `ohio` |
| **US East (N. Virginia) / `us-east-1`** | Virginia (US East) | `virginia` |
| **Europe (Frankfurt) / `eu-central-1`** | Frankfurt (EU Central) | `frankfurt` |
| **Asia Pacific (Singapore) / `ap-southeast-1`** | Singapore (Southeast Asia) | `singapore` |

If deploying with `render.yaml`, change the `region:` line (line 7) to your matching region before connecting your repository to Render:
```yaml
region: ohio # change to your Neon region (oregon, ohio, virginia, frankfurt, singapore)
```

---

### Option B: Native Python Runtime (via Blueprint / Build Script)

If you prefer Render's native Python runtime or deploy via `render.yaml`:
1. The included `render-build.sh` script installs Python dependencies, automatically provisions portable Node.js 20 in `/tmp` without needing root privileges, and runs `npm run build`.
2. In the Render Web Service configuration:
   - **Runtime**: `Python 3`
   - **Build Command**: `./render-build.sh`
   - **Start Command**: `cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips='*'`
   - **Health Check Path**: `/api/health`

---

## 5. Step 4: Configure Environment Variables

In your Render Web Service dashboard, navigate to **Environment** and add the following keys:

| Variable Name | Required | Example Dummy Value | Description |
| :--- | :---: | :--- | :--- |
| `DATABASE_URL` | **Yes** | `postgres://<user>:<password>@ep-xyz.aws.neon.tech/neondb?sslmode=require` | Neon PostgreSQL connection URI. |
| `JWT_SECRET` | **Yes** | `d4f8a619b039433e8b0e50f3c023d8c19a9b2c8e5f7a1d3b5e9f2a4c6e8b0d2` | 64-character random hex string for signing session cookies. Must not be empty or a default placeholder. |
| `GEMINI_API_KEY` | **Yes** | `your_gemini_api_key_here` | Google AI Studio Gemini API key. |
| `GEMINI_MODEL` | No | `gemini-3-flash-preview` | Primary AI model for resume parsing and structured scoring. |
| `GEMINI_FALLBACK_MODEL` | No | `gemini-3.1-flash-lite` | Fallback model invoked automatically on 429 quota exhaustion. |
| `APP_BASE_URL` | **Yes** | `https://cv-screener.onrender.com` | Full HTTPS URL of your Render web service (used for CORS and secure cookies). |
| `ALLOW_REGISTRATION` | No | `false` | Disables public registration on the login page (`false` by default). |
| `DEMO_MODE` | No | `false` | If set to `true`, auto-seeds sample jobs and candidates and displays an editorial banner. |
| `PORT` | No | `10000` | Port assigned by Render (automatically mapped to `$PORT`). |

> [!TIP]
> Generate a cryptographically strong `JWT_SECRET` locally by running:
> ```bash
> python -c "import secrets; print(secrets.token_hex(32))"
> ```

---

## 6. Step 5: Create the First HR Recruiter Account

Render's Free tier does not provide a web shell (`Render Shell` is a paid feature). Because your database is hosted on Neon (cloud PostgreSQL), you create the initial recruiter account by running the setup script from your local machine pointing directly to your Neon database:

### Creating the Admin Account Locally Against Neon

1. Ensure your `backend/.env` file contains your Neon connection string:
   ```bash
   DATABASE_URL=postgresql://<user>:<password>@ep-xyz.aws.neon.tech/neondb?sslmode=require
   ```
2. Run the secure interactive CLI script inside your local `backend` directory:
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe scripts/create_admin.py
   ```
   (On macOS / Linux: `python scripts/create_admin.py`)

3. Enter your recruiter email address (e.g. `recruiter@techwave.com`) and choose a strong password (minimum 10 characters). The script validates the password, hashes it with bcrypt, inserts the account directly into Neon, and exits.

4. Once created, open your deployed Render web application (or local instance) and log in with those credentials.

---

## 7. Step 6: Keep-Alive with UptimeRobot (Free Monitoring)

Render Free tier web services enter a suspended sleep state after **15 minutes** of inactivity, which causes subsequent requests to experience a 30–50 second cold start.

To prevent cold starts while keeping Neon within free limits:
1. Sign up for a free account at [https://uptimerobot.com](https://uptimerobot.com).
2. Click **Add New Monitor**:
   - **Monitor Type**: `HTTP(s)`
   - **Friendly Name**: `CV Screener Liveness`
   - **URL (or IP)**: `https://your-service-name.onrender.com/api/health`
   - **Monitoring Interval**: `5 minutes`
3. Click **Create Monitor**.

> [!NOTE]
> The `/api/health` endpoint is specifically designed to be lightweight: it returns `{"status":"ok"}` in < 5ms without querying PostgreSQL or invoking Gemini. This keeps Render's web container awake without consuming Neon active compute hours or Gemini rate limits.

---

## 8. Step 7: Redeployment Workflow

Whenever you push commits to GitHub:
- If **Auto-Deploy** is enabled, Render triggers a new build automatically.
- Alternatively, click **Manual Deploy** -> **Deploy latest commit** in the Render dashboard.
- Database tables and schema migrations execute safely during application startup in `init_db()`.

---

## 9. Troubleshooting

### 1. Build Failure: `npm: command not found`
- **Cause**: Using Render's native Python runtime without running `render-build.sh`.
- **Solution**: Switch the Web Service runtime to **Docker**, or ensure the **Build Command** is set to `./render-build.sh`.

### 2. Startup Refusal: `FATAL: Insecure or placeholder JWT_SECRET detected`
- **Cause**: The `JWT_SECRET` environment variable is either unset, less than 16 characters, or matches a default placeholder.
- **Solution**: Set a genuine random hex string (at least 32 characters) in Render's **Environment** tab.

### 3. Database Error: `sslmode=require` / Connection Dropped
- **Cause**: Neon serverless Postgres terminates idle TCP sockets after 5 minutes of inactivity.
- **Solution**: The application handles this automatically with `pool_pre_ping=True` and `pool_recycle=300`. If connecting with external tools, verify that `?sslmode=require` is appended to the connection URI.

### 4. 401 Unauthorized / Cookies Not Persisting
- **Cause**: Browser blocking cross-site cookies or mismatch between `APP_BASE_URL` and the visited domain.
- **Solution**:
  1. Access the app using `https://` (Render automatically issues SSL certificates).
  2. Confirm `APP_BASE_URL` in Render matches your exact URL (`https://your-app.onrender.com`).
  3. Ensure cookies are sent with `SameSite=Lax` and `Secure=True` (configured by default).

### 5. AI Offline Indicator in UI
- **Cause**: Missing or invalid `GEMINI_API_KEY`, or quota exhausted on the free tier.
- **Solution**: Check the Gemini indicator dot in the bottom-left sidebar. If red, hover or click to view the error detail. Verify that `GEMINI_API_KEY` is set correctly in Render environment variables.
