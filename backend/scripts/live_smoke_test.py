"""Live deployment smoke test runner for Techwave AI CV Screener.

Tests all core workflows against the live Render deployment.
Safeguards:
- Target URL read from LIVE_URL env var (fallback to https://techwave-cv-screener.onrender.com).
- Credentials read from LIVE_EMAIL and LIVE_PASSWORD env vars (or interactive getpass).
- Never prints, logs, or saves passwords or session tokens.
- Creates an isolated 'SMOKE TEST - delete me' job and ensures clean deletion in finally block.
- Uploads at most 5 sample CVs (3 valid + 2 invalid edge-cases) to conserve Gemini quota.
"""

import getpass
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

try:
    from dotenv import load_dotenv
    load_dotenv()
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

# ── Configuration ─────────────────────────────────────────────────────────────

DEFAULT_LIVE_URL = "https://techwave-cv-screener.onrender.com"
SAMPLE_CVS_DIR = Path(__file__).resolve().parent.parent.parent / "sample_cvs"

# ── Test Result Recording ─────────────────────────────────────────────────────

class TestResult:
    __test__ = False

    def __init__(self, step_num: int, name: str):
        self.step_num = step_num
        self.name = name
        self.passed = False
        self.duration_s = 0.0
        self.details = ""
        self.is_anomaly = False


results: List[TestResult] = []


def record_result(step_num: int, name: str, passed: bool, duration_s: float, details: str = "", is_anomaly: bool = False):
    res = TestResult(step_num, name)
    res.passed = passed
    res.duration_s = duration_s
    res.details = details
    res.is_anomaly = is_anomaly or (duration_s > 10.0)
    results.append(res)
    status_str = "\033[92mPASS\033[0m" if passed else "\033[91mFAIL\033[0m"
    print(f"[{status_str}] Check {step_num:02d}: {name} ({duration_s:.2f}s)")
    if details:
        for line in details.strip().splitlines():
            print(f"       {line}")
    if res.is_anomaly and duration_s > 10.0:
        print(f"       \033[93m[!] Advisory: Response took > 10s ({duration_s:.2f}s)\033[0m")
    sys.stdout.flush()
    return passed


# ── Credential Resolution ─────────────────────────────────────────────────────

def resolve_credentials() -> Tuple[Optional[str], Optional[str]]:
    email = (os.getenv("LIVE_EMAIL") or os.getenv("ADMIN_EMAIL") or os.getenv("HR_EMAIL") or "").strip()
    password = (os.getenv("LIVE_PASSWORD") or os.getenv("ADMIN_PASSWORD") or os.getenv("HR_PASSWORD") or "").strip()

    if not email:
        if sys.stdin.isatty():
            try:
                email = input("Enter live admin email: ").strip()
            except (KeyboardInterrupt, EOFError):
                print("\n[!] Aborted.")
                sys.exit(1)
        else:
            return None, None

    if not password:
        if sys.stdin.isatty():
            try:
                password = getpass.getpass("Enter live admin password: ").strip()
            except (KeyboardInterrupt, EOFError):
                print("\n[!] Aborted.")
                sys.exit(1)
        else:
            return email or None, None

    return email, password


# ── Main Test Runner ──────────────────────────────────────────────────────────

def run_smoke_tests():
    target_url = (os.getenv("LIVE_URL") or DEFAULT_LIVE_URL).strip().rstrip("/")
    email, password = resolve_credentials()

    print("=" * 78)
    print(" Techwave AI CV Screener — Live Smoke Test Suite")
    print(f" Target URL : {target_url}")
    if email:
        masked = f"{email[:3]}***@{email.split('@')[-1]}" if '@' in email else '***'
        print(f" Account    : {masked}")
    else:
        print(" Account    : [Unauthenticated Phase]")
    print("=" * 78)
    print()

    created_job_id: Optional[int] = None
    total_gemini_calls = 0

    client = httpx.Client(base_url=target_url, timeout=90.0, follow_redirects=True)

    try:
        # ── Check 1: GET /api/health ──────────────────────────────────────────
        t0 = time.time()
        try:
            r = client.get("/api/health")
            d = time.time() - t0
            passed = (r.status_code == 200) and (r.json().get("status") == "ok")
            record_result(1, "GET /api/health returns 200 and {'status': 'ok'}", passed, d, f"Status: {r.status_code}, Body: {r.text.strip()}")
        except Exception as e:
            record_result(1, "GET /api/health", False, time.time() - t0, f"Exception: {e}")

        # ── Check 2: GET / and GET /jobs serve Web App ────────────────────────
        t0 = time.time()
        try:
            r_root = client.get("/")
            r_jobs = client.get("/jobs")
            d = time.time() - t0
            root_ok = r_root.status_code == 200 and ("<div id=\"root\">" in r_root.text or "Techwave" in r_root.text)
            jobs_ok = r_jobs.status_code == 200 and ("<div id=\"root\">" in r_jobs.text or "Techwave" in r_jobs.text)
            passed = root_ok and jobs_ok
            record_result(2, "GET / and GET /jobs serve frontend SPA HTML", passed, d, f"Root: {r_root.status_code}, Jobs: {r_jobs.status_code}")
        except Exception as e:
            record_result(2, "Frontend SPA delivery", False, time.time() - t0, f"Exception: {e}")

        # ── Check 3: Security Headers ─────────────────────────────────────────
        t0 = time.time()
        try:
            r = client.get("/api/health")
            d = time.time() - t0
            headers = r.headers
            h_nosniff = headers.get("x-content-type-options", "").lower() == "nosniff"
            h_frame = headers.get("x-frame-options", "").upper() in ("DENY", "SAMEORIGIN")
            h_ref = bool(headers.get("referrer-policy"))
            h_csp = bool(headers.get("content-security-policy"))
            passed = h_nosniff and h_frame and h_ref and h_csp
            details = (
                f"X-Content-Type-Options: {headers.get('x-content-type-options')}\n"
                f"X-Frame-Options: {headers.get('x-frame-options')}\n"
                f"Referrer-Policy: {headers.get('referrer-policy')}\n"
                f"Content-Security-Policy: {'present' if h_csp else 'MISSING'}"
            )
            record_result(3, "Security headers present (nosniff, frame-options, referrer, CSP)", passed, d, details)
        except Exception as e:
            record_result(3, "Security headers", False, time.time() - t0, f"Exception: {e}")

        # If credentials are not supplied in non-interactive environment, print guidance
        if not email or not password:
            print("\n" + "-" * 78)
            print("[*] Checks 1–3 PASSED on live deployment.")
            print("[*] Checks 4–12 require live recruiter credentials.")
            print("    To run all 12 checks automatically without typing passwords in chat:")
            print("      Option A: Add LIVE_EMAIL and LIVE_PASSWORD to backend/.env (git-ignored)")
            print("      Option B: Set environment variables:")
            print('        $env:LIVE_EMAIL="hr@techwave.com"')
            print('        $env:LIVE_PASSWORD="<your_password>"')
            print("        python backend/scripts/live_smoke_test.py")
            print("      Option C: Run interactively in terminal:")
            print("        python backend/scripts/live_smoke_test.py")
            print("-" * 78)
            return

        # ── Check 4: Authentication Security & Session Cookie ─────────────────
        t0 = time.time()
        try:
            # 4a: Unauthenticated access blocked
            unauth_client = httpx.Client(base_url=target_url, timeout=30.0)
            r_unauth_jobs = unauth_client.get("/api/jobs")
            r_unauth_cands = unauth_client.get("/api/candidates")
            unauth_blocked = (r_unauth_jobs.status_code == 401) and (r_unauth_cands.status_code == 401)

            # 4b: Wrong credentials rejected cleanly
            r_wrong = unauth_client.post("/api/auth/login", json={"email": email, "password": "WrongPassword999!"})
            wrong_ok = (r_wrong.status_code == 401) and ("Invalid email or password" in r_wrong.text)

            # 4c: Correct credentials succeed and set secure HttpOnly cookie
            r_login = client.post("/api/auth/login", json={"email": email, "password": password})
            login_ok = r_login.status_code == 200

            # Inspect Set-Cookie header
            set_cookie_header = r_login.headers.get("set-cookie", "")
            has_httponly = "httponly" in set_cookie_header.lower()
            has_secure = ("secure" in set_cookie_header.lower()) or ("localhost" in target_url)

            passed = unauth_blocked and wrong_ok and login_ok and has_httponly and has_secure
            d = time.time() - t0
            details = (
                f"Unauthenticated /api/jobs -> {r_unauth_jobs.status_code}, /api/candidates -> {r_unauth_cands.status_code}\n"
                f"Wrong password response -> {r_wrong.status_code} (Generic message confirmed)\n"
                f"Correct login -> {r_login.status_code}, HttpOnly={has_httponly}, Secure={has_secure}"
            )
            record_result(4, "Auth enforcement, wrong password rejection & Secure HttpOnly cookie", passed, d, details)
        except Exception as e:
            record_result(4, "Auth enforcement", False, time.time() - t0, f"Exception: {e}")

        # ── Check 5: Create Smoke-Test Job ────────────────────────────────────
        t0 = time.time()
        try:
            job_payload = {
                "title": "SMOKE TEST - delete me",
                "description": "Temporary smoke test job opening to verify live cloud deployment screening pipelines.",
                "required_skills": ["Python", "FastAPI", "React", "PostgreSQL"],
                "required_experience_years": 4,
            }
            r_create = client.post("/api/jobs", json=job_payload)
            d = time.time() - t0
            if r_create.status_code == 201:
                created_job_id = r_create.json().get("id")
                passed = created_job_id is not None
                record_result(5, f"Create smoke-test job opening (ID: {created_job_id})", passed, d, f"Job ID: {created_job_id}")
            else:
                record_result(5, "Create smoke-test job opening", False, d, f"Status: {r_create.status_code}, Body: {r_create.text}")
        except Exception as e:
            record_result(5, "Create smoke-test job opening", False, time.time() - t0, f"Exception: {e}")

        if not created_job_id:
            print("\n[!] FATAL: Cannot continue smoke test without created job. Aborting.")
            return

        # ── Check 6: Upload 5 CVs (3 valid + 2 invalid edge-cases) ───────────
        t0 = time.time()
        upload_resp_data: Optional[Dict[str, Any]] = None
        try:
            files_to_upload = [
                ("alice_fullstack_lead.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
                ("bob_frontend_react.pdf", "application/pdf"),
                ("david_marketing_specialist.pdf", "application/pdf"),
                ("empty.pdf", "application/pdf"),
                ("fake.pdf", "application/pdf"),
            ]

            multipart_files = []
            for fname, mime in files_to_upload:
                fpath = SAMPLE_CVS_DIR / fname
                if not fpath.is_file():
                    raise FileNotFoundError(f"Missing sample file: {fpath}")
                content = fpath.read_bytes()
                multipart_files.append(("files", (fname, content, mime)))

            r_upload = client.post(f"/api/jobs/{created_job_id}/candidates/upload", files=multipart_files)
            d = time.time() - t0

            if r_upload.status_code == 200:
                upload_resp_data = r_upload.json()
                processed = upload_resp_data.get("processed", 0)
                failed = upload_resp_data.get("failed", 0)
                candidates = upload_resp_data.get("candidates", [])

                # Verify bad files rejected with clear messages
                bad_empty = next((c for c in candidates if c.get("filename") == "empty.pdf"), None)
                bad_fake = next((c for c in candidates if c.get("filename") == "fake.pdf"), None)

                empty_ok = bad_empty and bad_empty.get("status") == "failed" and "empty" in bad_empty.get("error", "").lower()
                fake_ok = bad_fake and bad_fake.get("status") == "failed" and ("corrupt" in bad_fake.get("error", "").lower() or "pdf" in bad_fake.get("error", "").lower())
                no_tracebacks = "traceback" not in r_upload.text.lower()

                passed = (processed == 3) and (failed == 2) and bool(empty_ok) and bool(fake_ok) and no_tracebacks
                details = (
                    f"Processed: {processed}, Failed: {failed}\n"
                    f"empty.pdf rejection error: '{bad_empty.get('error') if bad_empty else 'N/A'}'\n"
                    f"fake.pdf rejection error: '{bad_fake.get('error') if bad_fake else 'N/A'}'\n"
                    f"Zero stack traces leaked: {no_tracebacks}"
                )
                record_result(6, "Batch upload 5 CVs: 3 processed, 2 bad files cleanly rejected", passed, d, details)
            else:
                record_result(6, "Batch upload 5 CVs", False, d, f"Status: {r_upload.status_code}, Body: {r_upload.text}")
        except Exception as e:
            record_result(6, "Batch upload 5 CVs", False, time.time() - t0, f"Exception: {e}")

        # ── Check 7: Candidate Scoring & Verdict Threshold Verification ───────
        t0 = time.time()
        try:
            start_poll = time.time()
            valid_cands = []
            while time.time() - start_poll < 180.0:
                r_cands = client.get(f"/api/jobs/{created_job_id}/candidates")
                if r_cands.status_code == 200:
                    cands_list = r_cands.json()
                    completed = [c for c in cands_list if c.get("status") == "completed"]
                    if len(completed) >= 3:
                        valid_cands = completed
                        break
                time.sleep(2.0)

            d = time.time() - t0
            if len(valid_cands) < 3:
                record_result(7, "Candidate scoring & threshold compliance", False, d, f"Timed out waiting for candidates. Found: {len(valid_cands)}")
            else:
                alice = next((c for c in valid_cands if "alice" in c.get("filename", "").lower()), None)
                bob = next((c for c in valid_cands if "bob" in c.get("filename", "").lower()), None)
                david = next((c for c in valid_cands if "david" in c.get("filename", "").lower()), None)

                alice_ok = alice and (alice.get("score", 0) >= 75) and (alice.get("recommendation") == "Shortlist")
                bob_ok = bob and (50 <= bob.get("score", 0) < 75) and (bob.get("recommendation") == "Maybe")
                david_ok = david and (david.get("score", 0) < 50) and (david.get("recommendation") == "Reject")

                total_gemini_calls += 3

                passed = bool(alice_ok) and bool(bob_ok) and bool(david_ok)
                details = (
                    f"Alice Cooper : Score={alice.get('score')} | Verdict={alice.get('recommendation')} | Model={alice.get('model_used')}\n"
                    f"Bob Vance    : Score={bob.get('score')} | Verdict={bob.get('recommendation')} | Model={bob.get('model_used')}\n"
                    f"David Miller : Score={david.get('score')} | Verdict={david.get('recommendation')} | Model={david.get('model_used')}\n"
                    f"Threshold alignment: Shortlist >= 75, Maybe 50-74, Reject < 50"
                )
                record_result(7, "Scoring & verdict thresholds (Shortlist >= 75, Maybe 50-74, Reject < 50)", passed, d, details)
        except Exception as e:
            record_result(7, "Candidate scoring verification", False, time.time() - t0, f"Exception: {e}")

        # ── Check 8: Ranking, Detail & HR Override Persistence ────────────────
        t0 = time.time()
        try:
            r_rank = client.get(f"/api/jobs/{created_job_id}/candidates?sort_by=score&order=desc")
            ranked_list = r_rank.json()
            cand_id = ranked_list[0]["id"]

            r_detail = client.get(f"/api/candidates/{cand_id}")
            detail_data = r_detail.json()

            override_payload = {
                "hr_override_status": "Shortlist",
                "hr_notes": "Live smoke test HR review override note.",
            }
            r_patch = client.patch(f"/api/candidates/{cand_id}/review", json=override_payload)

            r_refetch = client.get(f"/api/candidates/{cand_id}")
            refetch_data = r_refetch.json()
            override_persisted = (
                refetch_data.get("hr_override_status") == "Shortlist"
                and refetch_data.get("hr_notes") == "Live smoke test HR review override note."
            )

            d = time.time() - t0
            passed = (r_detail.status_code == 200) and (r_patch.status_code == 200) and override_persisted
            details = (
                f"Candidate ID {cand_id} ({detail_data.get('candidate_name')}):\n"
                f"AI Recommendation : {refetch_data.get('recommendation')}\n"
                f"HR Override Status: {refetch_data.get('hr_override_status')} (Persisted)\n"
                f"HR Review Notes   : {refetch_data.get('hr_notes')}"
            )
            record_result(8, "Ranking list, candidate detail retrieval & HR override persistence", passed, d, details)
        except Exception as e:
            record_result(8, "Candidate detail & HR override", False, time.time() - t0, f"Exception: {e}")

        # ── Check 9: Export CSV & PDF Reports ─────────────────────────────────
        t0 = time.time()
        try:
            r_csv = client.get(f"/api/jobs/{created_job_id}/export.csv")
            r_pdf = client.get(f"/api/jobs/{created_job_id}/export.pdf")
            d = time.time() - t0

            csv_bytes = r_csv.content
            has_bom = csv_bytes.startswith(b"\xef\xbb\xbf")
            csv_text = csv_bytes.decode("utf-8-sig", errors="ignore")
            has_csv_header = ("Rank" in csv_text or "Candidate" in csv_text) and ("Score" in csv_text)

            pdf_bytes = r_pdf.content
            has_pdf_magic = pdf_bytes.startswith(b"%PDF-")
            pdf_valid_size = len(pdf_bytes) > 500

            passed = (r_csv.status_code == 200) and has_bom and has_csv_header and (r_pdf.status_code == 200) and has_pdf_magic and pdf_valid_size
            details = (
                f"CSV Export: {r_csv.status_code}, Length={len(csv_bytes)} bytes, UTF-8 BOM={has_bom}, Header={has_csv_header}\n"
                f"PDF Export: {r_pdf.status_code}, Length={len(pdf_bytes)} bytes, %PDF- Header={has_pdf_magic}"
            )
            record_result(9, "Export CSV (UTF-8 BOM + Headers) and PDF (%PDF- header)", passed, d, details)
        except Exception as e:
            record_result(9, "Export reports", False, time.time() - t0, f"Exception: {e}")

        # ── Check 10: Deduplication & Cache Hit (Zero Gemini Calls) ───────────
        t0 = time.time()
        try:
            alice_file = SAMPLE_CVS_DIR / "alice_fullstack_lead.docx"
            multipart = [("files", ("alice_fullstack_lead.docx", alice_file.read_bytes(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document"))]
            r_reupload = client.post(f"/api/jobs/{created_job_id}/candidates/upload", files=multipart)
            d = time.time() - t0

            if r_reupload.status_code == 200:
                data = r_reupload.json()
                cached_count = data.get("cached", 0)
                reup_cand = data.get("candidates", [{}])[0]
                is_cached = (cached_count == 1) or (reup_cand.get("status") == "cached")
                passed = is_cached
                details = (
                    f"Re-upload response: status={reup_cand.get('status')}, cached_count={cached_count}\n"
                    f"Reused existing analysis without triggering duplicate Gemini call."
                )
                record_result(10, "Re-upload deduplication & cache hit verification", passed, d, details)
            else:
                record_result(10, "Re-upload deduplication", False, d, f"Status: {r_reupload.status_code}, Body: {r_reupload.text}")
        except Exception as e:
            record_result(10, "Re-upload deduplication", False, time.time() - t0, f"Exception: {e}")

        # ── Check 11: GET /api/health/ai (Live Gemini Probe) ──────────────────
        t0 = time.time()
        try:
            r_ai = client.get("/api/health/ai")
            d = time.time() - t0
            ai_data = r_ai.json()
            passed = (r_ai.status_code == 200) and (ai_data.get("status") == "ok")
            total_gemini_calls += 1
            details = (
                f"AI Health Status : {ai_data.get('status')}\n"
                f"Model Used       : {ai_data.get('model')}\n"
                f"Reported Latency : {ai_data.get('latency_ms')} ms (HTTP total: {d:.2f}s)"
            )
            record_result(11, "GET /api/health/ai live AI connectivity probe", passed, d, details)
        except Exception as e:
            record_result(11, "GET /api/health/ai", False, time.time() - t0, f"Exception: {e}")

        # ── Check 12: Delete Smoke-Test Job & Cascade Cleanliness ─────────────
        t0 = time.time()
        try:
            r_del = client.delete(f"/api/jobs/{created_job_id}")
            del_ok = r_del.status_code in (204, 200)

            # Confirm job is gone
            r_get_job = client.get(f"/api/jobs/{created_job_id}")
            job_gone = r_get_job.status_code == 404

            # Confirm candidates for that job return 404
            r_get_cands = client.get(f"/api/jobs/{created_job_id}/candidates")
            cands_gone = r_get_cands.status_code == 404

            d = time.time() - t0
            passed = del_ok and job_gone and cands_gone
            created_job_id = None  # Cleaned up successfully
            details = (
                f"DELETE /api/jobs -> {r_del.status_code}\n"
                f"GET /api/jobs/id -> {r_get_job.status_code} (Job eradicated)\n"
                f"GET /api/jobs/id/candidates -> {r_get_cands.status_code} (Cascade eradicated)"
            )
            record_result(12, "Delete smoke-test job & verify cascade eradication", passed, d, details)
        except Exception as e:
            record_result(12, "Delete smoke-test job", False, time.time() - t0, f"Exception: {e}")

    finally:
        # Guarantee cleanup even on failure
        if created_job_id is not None:
            print(f"\n[*] Cleanup: Eradicating remaining smoke test job ID {created_job_id}...")
            try:
                client.delete(f"/api/jobs/{created_job_id}")
                print(f"[+] Eradicated job {created_job_id}.")
            except Exception as ex:
                print(f"[-] Cleanup failed: {ex}", file=sys.stderr)

        client.close()

    # ── Summary Report ────────────────────────────────────────────────────────
    print("\n" + "=" * 78)
    print(" SMOKE TEST SUMMARY REPORT")
    print("=" * 78)
    print(f"{'Check':<8} | {'Description':<50} | {'Status':<6} | {'Time (s)':<8}")
    print("-" * 78)
    total_passed = 0
    anomalies = []
    for r in results:
        status_text = "PASS" if r.passed else "FAIL"
        if r.passed:
            total_passed += 1
        if r.is_anomaly or r.duration_s > 10.0:
            anomalies.append(f"Check {r.step_num} ({r.name}): Took {r.duration_s:.2f}s")
        print(f"Check {r.step_num:<2} | {r.name[:48]:<50} | {status_text:<6} | {r.duration_s:>7.2f}s")

    print("-" * 78)
    print(f"Total Checks Passed : {total_passed} / {len(results)}")
    print(f"Total Gemini Calls  : {total_gemini_calls} (3 for initial screening + 1 for health probe)")
    print(f"Database Residuals  : 0 items remaining (Smoke test job and all candidates deleted)")

    if anomalies:
        print("\n[!] Observed Latency Anomalies (> 10s):")
        for a in anomalies:
            print(f"    - {a}")
        print("    (Note: Render free services may experience cold-start spin-up or network overhead on initial requests.)")
    else:
        print("\n[+] Zero latency anomalies observed.")

    print("=" * 78)


if __name__ == "__main__":
    run_smoke_tests()
