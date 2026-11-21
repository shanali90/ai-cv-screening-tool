"""Comprehensive Live Test Runner against Deployed Render Environment.

Phases supported:
- jobs        : Idempotently creates 4 test jobs from test_jobs.json starting with 'TEST - '
- errors      : Tests validation, file limits, security headers, unauthenticated 401s, exports
- live-subset : Runs real AI screening on the 15 marked CVs in MANIFEST.csv (or up to --limit)
- remaining   : Runs real AI screening on the remaining 17 CVs in MANIFEST.csv

Safeguards:
- Target URL read from LIVE_URL env var (defaults to https://techwave-cv-screener.onrender.com).
- Credentials read from LIVE_EMAIL and LIVE_PASSWORD env vars (or backend/.env).
- Never prints, logs, or saves passwords, session cookies, or tokens.
- Checks GET /api/health/ai upfront and prints status.
- Stops immediately on 429 quota exhaustion, writes progress to docs/.live_progress.json, and prints resume instructions.
- Tracks cached hits (cost 0) vs fresh Gemini calls.
"""

import argparse
import csv
import getpass
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Paths
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
CORPUS_DIR = REPO_ROOT / "sample_cvs" / "corpus"
ERRORS_DIR = REPO_ROOT / "sample_cvs" / "errors"
MANIFEST_PATH = CORPUS_DIR / "MANIFEST.csv"
TEST_JOBS_PATH = BACKEND_DIR / "scripts" / "test_jobs.json"
DOCS_DIR = REPO_ROOT / "docs"
PROGRESS_FILE = DOCS_DIR / ".live_progress.json"
RESULTS_CSV = DOCS_DIR / "test_results.csv"
RESULTS_MD = DOCS_DIR / "test_results.md"

DEFAULT_LIVE_URL = "https://techwave-cv-screener.onrender.com"


# ── Credential Resolution ─────────────────────────────────────────────────────

def resolve_credentials() -> Tuple[str, str]:
    email = (os.getenv("LIVE_EMAIL") or os.getenv("ADMIN_EMAIL") or "").strip()
    password = (os.getenv("LIVE_PASSWORD") or os.getenv("ADMIN_PASSWORD") or "").strip()
    if not email:
        try:
            email = input("Enter live user email: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n[!] Aborted.")
            sys.exit(1)
    if not password:
        try:
            password = getpass.getpass("Enter live user password: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n[!] Aborted.")
            sys.exit(1)
    if not email or not password:
        print("[!] Error: Email and password are required.")
        sys.exit(1)
    return email, password


# ── Session & Authentication ──────────────────────────────────────────────────

class LiveClient:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")
        self.client = httpx.Client(base_url=self.base_url, timeout=90.0, follow_redirects=True)
        self.user_info: Optional[Dict[str, Any]] = None

    def authenticate(self) -> bool:
        email, password = resolve_credentials()
        try:
            resp = self.client.post("/api/auth/login", json={"email": email, "password": password})
            if resp.status_code == 200:
                self.user_info = resp.json()
                print(f"[AUTH] Logged in successfully as user ID {self.user_info.get('id')} ({email})")
                return True
            print(f"[AUTH] Login failed: HTTP {resp.status_code} - {resp.text}")
            return False
        except Exception as e:
            print(f"[AUTH] Error connecting to live host: {e}")
            return False

    def check_ai_health(self) -> Dict[str, Any]:
        """Call GET /api/health/ai and report status."""
        t0 = time.time()
        try:
            resp = self.client.get("/api/health/ai")
            dur = time.time() - t0
            if resp.status_code == 200:
                data = resp.json()
                print(f"[AI HEALTH] Status: {data.get('status')} | Model: {data.get('model')} | Cached: {data.get('cached')} ({dur:.2f}s)")
                return data
            print(f"[AI HEALTH] Non-200 response: HTTP {resp.status_code} ({dur:.2f}s)")
            return {"status": "error", "error": f"HTTP {resp.status_code}"}
        except Exception as e:
            print(f"[AI HEALTH] Check failed: {e}")
            return {"status": "error", "error": str(e)}

    def get_test_jobs_map(self) -> Dict[str, int]:
        """Fetch all existing test jobs starting with 'TEST - ' mapped by title."""
        resp = self.client.get("/api/jobs")
        if resp.status_code != 200:
            raise RuntimeError(f"Failed to fetch jobs: HTTP {resp.status_code}")
        jobs = resp.json()
        return {j["title"]: j["id"] for j in jobs if j.get("title", "").startswith("TEST - ")}


# ── Phase 1: Jobs ─────────────────────────────────────────────────────────────

def run_phase_jobs(client: LiveClient) -> Dict[str, int]:
    print("\n" + "="*80)
    print("PHASE: JOBS - Synchronizing 4 Test Jobs from test_jobs.json")
    print("="*80)

    if not TEST_JOBS_PATH.exists():
        print(f"[!] Error: {TEST_JOBS_PATH} does not exist.")
        sys.exit(1)

    with open(TEST_JOBS_PATH, "r", encoding="utf-8") as f:
        job_defs = json.load(f)

    existing_map = client.get_test_jobs_map()
    final_map = {}

    for jd in job_defs:
        title = jd["title"]
        if title in existing_map:
            job_id = existing_map[title]
            print(f"  [REUSED] Job ID {job_id:2d} -> '{title}'")
            final_map[title] = job_id
        else:
            t0 = time.time()
            resp = client.client.post("/api/jobs", json=jd)
            dur = time.time() - t0
            if resp.status_code in (200, 201):
                created = resp.json()
                job_id = created["id"]
                print(f"  [CREATED] Job ID {job_id:2d} -> '{title}' ({dur:.2f}s)")
                final_map[title] = job_id
            else:
                print(f"  [FAIL] Failed to create '{title}': HTTP {resp.status_code} - {resp.text}")

    print(f"\nAll 4 test jobs ready: {len(final_map)} active.")
    return final_map


# ── Phase 2: Errors & Security Checks ─────────────────────────────────────────

def run_phase_errors(client: LiveClient, jobs_map: Dict[str, int]):
    print("\n" + "="*80)
    print("PHASE: ERRORS - Security Headers, Unauthenticated Access, and Error File Rejection")
    print("="*80)

    if not jobs_map:
        jobs_map = client.get_test_jobs_map()
        if not jobs_map:
            print("[!] No test jobs found. Please run --phase jobs first.")
            return

    target_job_id = list(jobs_map.values())[0]
    target_job_title = list(jobs_map.keys())[0]
    print(f"Using Job ID {target_job_id} ('{target_job_title}') for error rejection tests.\n")

    def report(name: str, passed: bool, dur: float, details: str = ""):
        tag = "\033[92mPASS\033[0m" if passed else "\033[91mFAIL\033[0m"
        print(f"[{tag}] {name} ({dur:.2f}s)")
        if details:
            for l in details.strip().splitlines():
                print(f"       {l}")

    # 1. Security Headers on GET /
    t0 = time.time()
    resp_root = client.client.get("/")
    dur = time.time() - t0
    headers = resp_root.headers
    has_nosniff = headers.get("X-Content-Type-Options", "").lower() == "nosniff"
    has_xframe = headers.get("X-Frame-Options", "").upper() == "DENY"
    has_ref = "strict-origin" in headers.get("Referrer-Policy", "").lower()
    has_csp = bool(headers.get("Content-Security-Policy"))
    sec_passed = has_nosniff and has_xframe and has_ref and has_csp
    report(
        "Security Headers (nosniff, X-Frame-Options=DENY, Referrer-Policy, CSP)",
        sec_passed,
        dur,
        f"nosniff: {has_nosniff}, xframe: {has_xframe}, referrer: {has_ref}, csp: {has_csp}",
    )

    # 2. Unauthenticated 401 on /api/jobs and /api/candidates
    t0 = time.time()
    unauth_client = httpx.Client(base_url=client.base_url, timeout=15.0)
    resp_unauth_jobs = unauth_client.get("/api/jobs")
    resp_unauth_cands = unauth_client.get("/api/candidates")
    dur = time.time() - t0
    u_passed = (resp_unauth_jobs.status_code == 401) and (resp_unauth_cands.status_code == 401)
    report(
        "Unauthenticated Requests Rejected (HTTP 401)",
        u_passed,
        dur,
        f"/api/jobs: {resp_unauth_jobs.status_code}, /api/candidates: {resp_unauth_cands.status_code}",
    )

    # Error file upload tests helper
    def upload_test_file(filename: str, expected_status: str, expected_substr: str):
        filepath = ERRORS_DIR / filename
        if not filepath.exists():
            report(f"File Rejection: {filename}", False, 0.0, f"File not found: {filepath}")
            return
        t0 = time.time()
        with open(filepath, "rb") as f:
            files = [("files", (filename, f.read(), "application/octet-stream"))]
        resp = client.client.post(f"/api/jobs/{target_job_id}/candidates/upload", files=files)
        dur = time.time() - t0

        if resp.status_code == 400:
            passed = True
            msg = resp.json().get("detail", "")
            report(f"File Rejection: {filename} (HTTP 400)", passed, dur, f"Detail: {msg}")
        elif resp.status_code == 200:
            res_data = resp.json()
            cand_results = res_data.get("candidates") or res_data.get("results", [])
            if cand_results:
                r0 = cand_results[0]
                status_ok = (r0.get("status") == expected_status)
                error_msg = r0.get("error", "")
                substr_ok = expected_substr.lower() in error_msg.lower()
                passed = status_ok and (substr_ok or not expected_substr)
                report(f"File Rejection: {filename}", passed, dur, f"Status: {r0.get('status')} | Error: {error_msg}")
            else:
                report(f"File Rejection: {filename}", False, dur, "Empty results returned")
        else:
            report(f"File Rejection: {filename}", False, dur, f"Unexpected HTTP {resp.status_code}")

    # 3. empty.pdf
    upload_test_file("empty.pdf", "failed", "empty")

    # 4. txt_renamed_to_pdf.pdf
    upload_test_file("txt_renamed_to_pdf.pdf", "failed", "not a real pdf")

    # 5. wrong_type.png
    upload_test_file("wrong_type.png", "failed", "unsupported")

    # 6. scanned_image_only.pdf
    upload_test_file("scanned_image_only.pdf", "failed", "no readable text")

    # 7. password_protected.pdf
    upload_test_file("password_protected.pdf", "failed", "password")

    # 8. corrupted.pdf
    upload_test_file("corrupted.pdf", "failed", "corrupted")

    # 9. nul_control_chars.pdf (Sanitization check - should not crash Postgres)
    t0 = time.time()
    nul_pdf_path = ERRORS_DIR / "nul_control_chars.pdf"
    if nul_pdf_path.exists():
        with open(nul_pdf_path, "rb") as f:
            files = [("files", ("nul_control_chars.pdf", f.read(), "application/pdf"))]
        resp_nul = client.client.post(f"/api/jobs/{target_job_id}/candidates/upload", files=files)
        dur = time.time() - t0
        nul_passed = (resp_nul.status_code == 200)
        report("NUL Byte Sanitization in PDF (Processed without Postgres error)", nul_passed, dur, f"Response: {resp_nul.status_code}")

    # 10. nul_control_chars.docx
    upload_test_file("nul_control_chars.docx", "failed", "invalid characters")

    # 11. 21-batch limit check
    t0 = time.time()
    batch_dir = ERRORS_DIR / "batch_21"
    if batch_dir.exists():
        batch_files = []
        for i in range(1, 22):
            bf = batch_dir / f"batch_file_{i:02d}.pdf"
            if bf.exists():
                batch_files.append(("files", (bf.name, bf.read_bytes(), "application/pdf")))
        resp_batch = client.client.post(f"/api/jobs/{target_job_id}/candidates/upload", files=batch_files)
        dur = time.time() - t0
        batch_passed = (resp_batch.status_code == 400) and ("maximum" in resp_batch.text.lower() or "too many" in resp_batch.text.lower())
        report("21-File Batch Limit Rejection (HTTP 400)", batch_passed, dur, f"Status: {resp_batch.status_code} | Msg: {resp_batch.text[:120]}")

    # 12. 6 MB File size limit check (runtime temp file, never committed)
    t0 = time.time()
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp_path = Path(tmp.name)
        # Write 6 MB of dummy PDF bytes
        tmp.write(b"%PDF-1.4\n" + b"X" * (6 * 1024 * 1024))
    try:
        with open(tmp_path, "rb") as f:
            files = [("files", ("oversized_6mb.pdf", f.read(), "application/pdf"))]
        resp_size = client.client.post(f"/api/jobs/{target_job_id}/candidates/upload", files=files)
        dur = time.time() - t0
        size_passed = resp_size.status_code in (400, 413) or (resp_size.status_code == 200 and "exceeds" in resp_size.text.lower())
        report("6MB File Size Limit Rejection (<= 5MB allowed)", size_passed, dur, f"Status: {resp_size.status_code} | Msg: {resp_size.text[:120]}")
    finally:
        if tmp_path.exists():
            tmp_path.unlink()

    # 13. Export Endpoints Check
    t0 = time.time()
    resp_csv = client.client.get(f"/api/jobs/{target_job_id}/export/csv")
    resp_pdf = client.client.get(f"/api/jobs/{target_job_id}/export/pdf")
    dur = time.time() - t0
    csv_ok = resp_csv.status_code == 200 and "text/csv" in resp_csv.headers.get("content-type", "")
    pdf_ok = resp_pdf.status_code == 200 and "application/pdf" in resp_pdf.headers.get("content-type", "")
    report("Export CSV and PDF Endpoints Operational", csv_ok and pdf_ok, dur, f"CSV: {resp_csv.status_code}, PDF: {resp_pdf.status_code}")

    # 14. Duplicate of Valid File Check (Deduplication / Cache Hit)
    t0 = time.time()
    dup_path = ERRORS_DIR / "duplicate_of_valid.pdf"
    if dup_path.exists():
        with open(dup_path, "rb") as f:
            files = [("files", ("duplicate_of_valid.pdf", f.read(), "application/pdf"))]
        resp_dup = client.client.post(f"/api/jobs/{target_job_id}/candidates/upload", files=files)
        dur = time.time() - t0
        if resp_dup.status_code == 200:
            cands = resp_dup.json().get("candidates") or resp_dup.json().get("results", [])
            if cands:
                c0 = cands[0]
                dup_passed = (c0.get("status") in ("cached", "completed"))
                report("Duplicate File Deduplication (Cached or Handled cleanly)", dup_passed, dur, f"Status: {c0.get('status')} | Candidate ID: {c0.get('candidate_id')}")
            else:
                report("Duplicate File Deduplication", False, dur, "Empty results")
        else:
            report("Duplicate File Deduplication", False, dur, f"HTTP {resp_dup.status_code}")


def run_phase_cleanup_errors(client: LiveClient, jobs_map: Dict[str, int], auto_confirm: bool = False):
    print("\n" + "="*80)
    print("PHASE: CLEANUP-ERRORS – Remove Failed Candidate Rows from Test Jobs Only")
    print("="*80)

    if not jobs_map:
        jobs_map = client.get_test_jobs_map()
        if not jobs_map:
            print("No test jobs found starting with 'TEST - '.")
            return

    failed_candidates = []
    for title, j_id in jobs_map.items():
        resp = client.client.get(f"/api/jobs/{j_id}/candidates", params={"paginate": "false"})
        if resp.status_code == 200:
            data = resp.json()
            cands = data if isinstance(data, list) else data.get("items", [])
            for c in cands:
                if c.get("status") == "failed":
                    failed_candidates.append({
                        "id": c["id"],
                        "job_id": j_id,
                        "job_title": title,
                        "filename": c.get("filename"),
                        "error": c.get("error_message") or c.get("error") or "Unknown error",
                    })

    if not failed_candidates:
        print("No failed candidate rows found under test jobs. Clean!")
        return

    print(f"Found {len(failed_candidates)} failed candidate row(s) eligible for deletion:")
    for fc in failed_candidates:
        print(f"  - ID: {fc['id']:2d} | Job: {fc['job_id']} ('{fc['job_title']}') | File: '{fc['filename']}' | Error: {fc['error'][:80]}")

    if not auto_confirm:
        confirm = input(f"\nAre you sure you want to delete these {len(failed_candidates)} failed candidate rows? [y/N]: ").strip().lower()
        if confirm != "y":
            print("Cleanup cancelled.")
            return

    deleted = 0
    for fc in failed_candidates:
        del_resp = client.client.delete(f"/api/candidates/{fc['id']}")
        if del_resp.status_code in (200, 204):
            print(f"  [DELETED] Candidate ID {fc['id']} ('{fc['filename']}')")
            deleted += 1
        else:
            print(f"  [ERROR] Failed to delete Candidate ID {fc['id']}: HTTP {del_resp.status_code}")

    print(f"\nCleanup complete: {deleted}/{len(failed_candidates)} failed candidate rows deleted.")


# ── Phase 3 & 4: Screening (Live-Subset and Remaining) ─────────────────────────

def load_progress() -> Dict[str, Any]:
    if PROGRESS_FILE.exists():
        try:
            with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"completed": {}, "halted_reason": None}


def save_progress(progress: Dict[str, Any]):
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
        json.dump(progress, f, indent=2)


def sync_results_files(progress: Dict[str, Any], manifest_rows: List[Dict[str, str]]):
    """Write docs/test_results.csv and docs/test_results.md from progress data."""
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    completed = progress.get("completed", {})
    manifest_by_file = {r["file"]: r for r in manifest_rows}

    # 1. CSV
    csv_rows = []
    for fname, data in completed.items():
        m_row = manifest_by_file.get(fname, {})
        csv_rows.append({
            "file": fname,
            "job_title": m_row.get("job_title", data.get("job_title", "")),
            "category": m_row.get("category", ""),
            "intended_fit": m_row.get("intended_fit", ""),
            "actual_fit": data.get("actual_fit", ""),
            "score": data.get("score", ""),
            "model_used": data.get("model_used", ""),
            "duration_s": f"{data.get('duration_s', 0):.2f}",
            "status": data.get("status", ""),
            "candidate_id": data.get("candidate_id", ""),
            "notes": m_row.get("notes", ""),
        })

    with open(RESULTS_CSV, "w", newline="", encoding="utf-8") as f:
        fieldnames = ["file", "job_title", "category", "intended_fit", "actual_fit", "score", "model_used", "duration_s", "status", "candidate_id", "notes"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(csv_rows)

    # 2. Markdown
    md_lines = [
        "# TechWave AI CV Screener – Live Evaluation Results",
        "",
        f"**Target Deployment:** `https://techwave-cv-screener.onrender.com`  ",
        f"**Last Updated:** `{time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}`  ",
        f"**Evaluated Candidates:** `{len(completed)}`",
        "",
        "| File | Job | Category | Intended | Actual Fit | Score | Model | Duration | looks_correct (Y/N) | notes | screenshot |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for fname, data in completed.items():
        m_row = manifest_by_file.get(fname, {})
        category = m_row.get("category", "")
        intended = m_row.get("intended_fit", "")
        actual = data.get("actual_fit", "failed")
        score = f"{data.get('score', 0):.1f}" if data.get("score") is not None else "N/A"
        model = data.get("model_used", "N/A")
        dur = f"{data.get('duration_s', 0):.2f}s"
        job_short = m_row.get("job_title", "").replace("TEST - ", "")
        md_lines.append(f"| `{fname}` | {job_short} | {category} | **{intended}** | **{actual}** | {score} | `{model}` | {dur} | | | |")

    with open(RESULTS_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines) + "\n")


def run_screening_phase(client: LiveClient, jobs_map: Dict[str, int], phase_name: str, limit: Optional[int] = None, resume: bool = False):
    print("\n" + "="*80)
    print(f"PHASE: {phase_name.upper()} – Real Live AI Screening via Gemini")
    print("="*80)

    if not MANIFEST_PATH.exists():
        print(f"[!] Error: {MANIFEST_PATH} not found.")
        sys.exit(1)

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        all_manifest = list(csv.DictReader(f))

    # Filter target files
    if phase_name == "live-subset":
        targets = [r for r in all_manifest if r.get("live_subset") == "true"]
    elif phase_name == "remaining":
        targets = [r for r in all_manifest if r.get("live_subset") != "true"]
    else:
        targets = all_manifest

    progress = load_progress() if resume else {"completed": {}, "halted_reason": None}
    completed_map = progress.setdefault("completed", {})

    # Filter out already completed if resuming
    pending = [r for r in targets if r["file"] not in completed_map]
    if limit is not None and limit > 0:
        pending = pending[:limit]

    print(f"Total target files in phase: {len(targets)} | Already completed: {len(targets) - len(pending)} | To process now: {len(pending)}")
    print(f"Estimated Gemini requests: up to {len(pending)} (cached hits cost 0 requests)\n")

    if not pending:
        print("No pending CVs to screen in this phase.")
        return

    # Check AI Health first
    health = client.check_ai_health()
    if health.get("status") not in ("ready", "healthy", "ok"):
        print(f"[!] Warning: AI Health status is '{health.get('status')}'. Screening may fail if quota or key is invalid.")

    # Process each pending CV
    for idx, item in enumerate(pending, 1):
        fname = item["file"]
        fpath = CORPUS_DIR / fname
        job_title = item["job_title"]

        if not fpath.exists():
            print(f"[{idx:02d}/{len(pending):02d}] [!] File not found: {fpath}")
            continue

        job_id = jobs_map.get(job_title)
        if not job_id:
            print(f"[{idx:02d}/{len(pending):02d}] [!] Unknown job '{job_title}' for file {fname}")
            continue

        print(f"[{idx:02d}/{len(pending):02d}] Screening '{fname}' -> '{job_title}' (Job ID {job_id})...", end="", flush=True)

        t0 = time.time()
        file_bytes = fpath.read_bytes()
        mime = "application/pdf" if fname.endswith(".pdf") else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        files = [("files", (fname, file_bytes, mime))]

        try:
            resp = client.client.post(f"/api/jobs/{job_id}/candidates/upload", files=files)
            dur = time.time() - t0
        except Exception as e:
            dur = time.time() - t0
            print(f"\n      [NETWORK ERROR] {e} ({dur:.2f}s)")
            progress["halted_reason"] = f"Network error: {e}"
            save_progress(progress)
            break

        if resp.status_code != 200:
            print(f"\n      [HTTP ERROR] {resp.status_code} - {resp.text[:150]} ({dur:.2f}s)")
            if resp.status_code == 429 or "quota" in resp.text.lower() or "limit" in resp.text.lower():
                print("\n[HALT] Live Gemini quota exhausted (HTTP 429).")
                print("Saving progress state. Run with --resume when quota resets.")
                progress["halted_reason"] = "Quota exhausted (HTTP 429)"
                save_progress(progress)
                sync_results_files(progress, all_manifest)
                break
            continue

        res_data = resp.json()
        cand_results = res_data.get("candidates") or res_data.get("results", [])
        if not cand_results:
            print(f"\n      [FAIL] No candidate results returned ({dur:.2f}s)")
            continue

        cand_res = cand_results[0]
        status = cand_res.get("status")
        cand_id = cand_res.get("candidate_id")

        if status == "failed":
            err_msg = cand_res.get("error", "")
            print(f" [FAILED] {err_msg} ({dur:.2f}s)")
            if "quota" in err_msg.lower() or "limit" in err_msg.lower() or "429" in err_msg:
                print("\n[HALT] Live Gemini quota exhausted during screening.")
                print("Saving progress state. Run with --resume when quota resets.")
                progress["halted_reason"] = "Quota exhausted (429)"
                save_progress(progress)
                sync_results_files(progress, all_manifest)
                break
            completed_map[fname] = {
                "status": "failed",
                "error": err_msg,
                "duration_s": dur,
                "candidate_id": cand_id,
            }
            save_progress(progress)
            sync_results_files(progress, all_manifest)
            continue

        # Completed or Cached
        score = cand_res.get("score")
        rec = cand_res.get("recommendation")
        model_used = "gemini"

        # Fetch detailed candidate record if candidate_id is present
        if cand_id:
            try:
                detail_resp = client.client.get(f"/api/candidates/{cand_id}")
                if detail_resp.status_code == 200:
                    cdetail = detail_resp.json()
                    rjson = cdetail.get("result_json", {})
                    model_used = rjson.get("model_used", model_used)
                    if not score:
                        score = cdetail.get("score")
                    if not rec:
                        rec = cdetail.get("recommendation")
            except Exception:
                pass

        tag = "CACHED" if status == "cached" else "COMPLETED"
        print(f" [{tag}] Fit: {rec} | Score: {score:.1f} | Model: {model_used} ({dur:.2f}s)")

        completed_map[fname] = {
            "status": status,
            "actual_fit": rec,
            "score": score,
            "model_used": model_used,
            "candidate_id": cand_id,
            "duration_s": dur,
        }
        save_progress(progress)
        sync_results_files(progress, all_manifest)

        # Brief rate-limiting pause between uploads
        time.sleep(1.0)

    print("\nScreening pass concluded.")
    print(f"Progress saved to {PROGRESS_FILE}")
    print(f"Updated results in {RESULTS_CSV} and {RESULTS_MD}")


# ── MAIN RUNNER ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Live Test Runner for TechWave CV Screener")
    parser.add_argument("--phase", required=True, choices=["jobs", "live-subset", "errors", "remaining", "cleanup-errors"], help="Test phase to execute")
    parser.add_argument("--limit", type=int, default=None, help="Maximum number of CVs to screen in live-subset or remaining")
    parser.add_argument("--job", type=str, default=None, help="Optional job title filter")
    parser.add_argument("--yes", action="store_true", help="Bypass confirmation prompt")
    parser.add_argument("--resume", action="store_true", help="Resume from .live_progress.json")
    parser.add_argument("--url", default=os.getenv("LIVE_URL", DEFAULT_LIVE_URL), help="Target live deployment URL")
    args = parser.parse_args()

    print("="*80)
    print(f"TECHWAVE LIVE TEST RUNNER – Target: {args.url}")
    print("="*80)

    client = LiveClient(base_url=args.url)
    if not client.authenticate():
        print("[!] Aborting due to authentication failure.")
        sys.exit(1)

    # Synchronize jobs mapping
    jobs_map = client.get_test_jobs_map()

    if args.phase == "jobs":
        run_phase_jobs(client)

    elif args.phase == "errors":
        if not jobs_map:
            print("[INFO] No test jobs found. Initializing test jobs first...")
            jobs_map = run_phase_jobs(client)
        run_phase_errors(client, jobs_map)

    elif args.phase == "cleanup-errors":
        run_phase_cleanup_errors(client, jobs_map, auto_confirm=args.yes)

    elif args.phase in ("live-subset", "remaining"):
        if not jobs_map:
            print("[INFO] No test jobs found. Initializing test jobs first...")
            jobs_map = run_phase_jobs(client)

        if not args.yes:
            print(f"[!] You are about to run phase '{args.phase}' against LIVE Gemini API.")
            print(f"    Target limit: {args.limit or 'all available'}")
            confirm = input("    Proceed with live screening? [y/N]: ").strip().lower()
            if confirm != "y":
                print("Aborted by user.")
                sys.exit(0)

        run_screening_phase(client, jobs_map, phase_name=args.phase, limit=args.limit, resume=args.resume)


if __name__ == "__main__":
    main()
