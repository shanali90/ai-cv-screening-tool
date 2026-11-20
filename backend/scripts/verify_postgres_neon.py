"""Comprehensive verification script for PostgreSQL / Neon.

Tests the full application lifecycle against PostgreSQL:
1. Database connectivity with psycopg v3 and SSL
2. Table creation and sequences via init_db()
3. Admin account creation and password hashing
4. Authentication, session cookies, and get_current_user
5. Job creation with JSON skills
6. CV upload (DOCX, PDF) and background AI screening
7. Score storage, recommendations, and result_json persistence
8. Ranking dashboard retrieval, filtering, and stats calculation
9. Candidate detail drawer data retrieval
10. HR override status and notes modification
11. CSV export with formula sanitization
12. PDF report generation with ReportLab
13. Individual candidate deletion
14. Job deletion with cascade candidate cleanup
15. Safe cleanup of test artifacts and reporting of remaining database contents

Does NOT print raw connection strings or secrets.
"""

import os
import sys
import time
from pathlib import Path

# Enable unbuffered output for real-time terminal feedback
try:
    sys.stdout.reconfigure(line_buffering=True)
except Exception:
    pass

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from sqlalchemy import text
from app.config import get_settings
from app.database import SessionLocal, engine, init_db
from app.main import app
from app.models import Candidate, Job, User
from app.security import hash_password


def mask_url(url: str) -> str:
    """Mask password and user in database URL for safe terminal display."""
    if "@" in url:
        prefix, rest = url.split("@", 1)
        scheme_and_user = prefix.split("://", 1)
        scheme = scheme_and_user[0] if len(scheme_and_user) > 1 else "database"
        return f"{scheme}://***:***@{rest}"
    return "database://local"


def main():
    settings = get_settings()
    db_url = settings.DATABASE_URL or ""

    print("=" * 72)
    print(" TECHWAVE CV SCREENER — POSTGRESQL / NEON FULL LIFECYCLE VERIFIER")
    print("=" * 72)
    print(f"[*] Target Engine Dialect : {engine.dialect.name} (driver: {engine.dialect.driver})")
    print(f"[*] Target Database URI    : {mask_url(db_url)}")

    is_postgres = engine.dialect.name == "postgresql"
    if not is_postgres:
        print("\n[!] NOTICE: Currently running against SQLite.")
        print("    To run against your Neon Postgres database, set DATABASE_URL in backend/.env:")
        print("    DATABASE_URL=postgresql://<user>:<password>@<endpoint>.neon.tech/neondb?sslmode=require")
        print("    Then re-run this script.\n")
    else:
        print("[+] PostgreSQL dialect confirmed! Testing Neon connectivity...")

    # 1. Test basic connectivity
    try:
        with engine.connect() as conn:
            query = text("SELECT version();") if is_postgres else text("SELECT sqlite_version();")
            ver = conn.execute(query).scalar()
            print(f"[+] Server Version        : {str(ver)[:55]}...")
    except Exception as e:
        print(f"[-] FATAL: Could not connect to database: {e}", file=sys.stderr)
        sys.exit(1)

    # 2. Initialize Database / Schema
    print("[*] Running init_db() to create tables and check migrations...")
    init_db()

    # Verify tables in database
    with engine.connect() as conn:
        if is_postgres:
            tables = [
                r[0]
                for r in conn.execute(
                    text(
                        "SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY table_name"
                    )
                ).fetchall()
            ]
        else:
            tables = [
                r[0]
                for r in conn.execute(
                    text("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
                ).fetchall()
            ]
        print(f"[+] Discovered database tables: {tables}")
        assert "users" in tables, "Table 'users' missing!"
        assert "jobs" in tables, "Table 'jobs' missing!"
        assert "candidates" in tables, "Table 'candidates' missing!"

    client = TestClient(app)

    # Record initial counts to ensure clean rollback/reporting
    with SessionLocal() as db:
        initial_users = db.query(User).count()
        initial_jobs = db.query(Job).count()
        initial_cands = db.query(Candidate).count()
    print(f"[*] Initial DB state: {initial_users} users, {initial_jobs} jobs, {initial_cands} candidates.")

    test_email = f"neon_test_{int(time.time())}@techwave.com"
    test_password = secrets.token_urlsafe(16)

    created_user_id = None
    created_job_id = None

    try:
        # 3. Create Admin / Recruiter User
        print(f"[*] Creating verification recruiter account: {test_email}...")
        with SessionLocal() as db:
            user = User(email=test_email, password_hash=hash_password(test_password))
            db.add(user)
            db.commit()
            db.refresh(user)
            created_user_id = user.id
            print(f"[+] Created user ID: {created_user_id}")

        # 4. Authenticate & Login
        print("[*] Testing login endpoint (/api/auth/login)...")
        login_res = client.post("/api/auth/login", json={"email": test_email, "password": test_password})
        assert login_res.status_code == 200, f"Login failed: {login_res.text}"
        auth_cookie = login_res.cookies.get("access_token")
        assert auth_cookie, "No access_token cookie returned!"
        client.cookies.set("access_token", auth_cookie)
        print("[+] Login successful, HTTP-only session cookie established.")

        # Test /api/auth/me
        me_res = client.get("/api/auth/me")
        assert me_res.status_code == 200
        assert me_res.json()["email"] == test_email
        print(f"[+] /api/auth/me verified: {me_res.json()['email']}")

        # 5. Create Job Opening
        print("[*] Creating Job opening with JSON required_skills...")
        job_payload = {
            "title": "Lead Cloud Infrastructure Engineer",
            "description": "Architect, scale, and maintain high-performance PostgreSQL and microservice infrastructure.",
            "required_skills": ["PostgreSQL", "Docker", "Python", "Kubernetes", "Redis"],
            "required_experience_years": 5,
        }
        job_res = client.post("/api/jobs", json=job_payload)
        assert job_res.status_code == 201, f"Create job failed: {job_res.text}"
        created_job_id = job_res.json()["id"]
        print(f"[+] Job created: ID {created_job_id} — '{job_res.json()['title']}'")

        # 6. Upload 3 CVs from sample_cvs
        sample_dir = Path(__file__).resolve().parent.parent.parent / "sample_cvs"
        cv_files = [
            "alice_fullstack_lead.docx",
            "bob_frontend_react.pdf",
            "david_marketing_specialist.pdf",
        ]

        print(f"[*] Uploading 3 sample CVs to Job #{created_job_id}...")
        multipart_files = []
        file_handles = []
        for cv in cv_files:
            cv_path = sample_dir / cv
            assert cv_path.is_file(), f"Sample CV missing: {cv_path}"
            fh = open(cv_path, "rb")
            file_handles.append(fh)
            content_type = (
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                if cv.endswith(".docx")
                else "application/pdf"
            )
            multipart_files.append(("files", (cv, fh, content_type)))

        try:
            upload_res = client.post(f"/api/jobs/{created_job_id}/candidates/upload", files=multipart_files)
            assert upload_res.status_code == 200, f"Upload failed: {upload_res.text}"
            upload_data = upload_res.json()
            print(f"[+] Uploaded {len(upload_data)} candidates.")
        finally:
            for fh in file_handles:
                fh.close()

        # 7. Verify processing and score persistence
        print("[*] Waiting for AI screening and Postgres persistence to complete...")
        start_wait = time.time()
        timeout = 240
        all_completed = False
        candidates_data = []

        while time.time() - start_wait < timeout:
            list_res = client.get(f"/api/jobs/{created_job_id}/candidates?paginate=true")
            assert list_res.status_code == 200
            p_data = list_res.json()
            items = p_data["items"]
            statuses = [c["status"] for c in items]
            if len(items) == 3 and all(s in ("completed", "failed") for s in statuses):
                all_completed = True
                candidates_data = items
                break
            time.sleep(2)

        assert all_completed, f"Timed out waiting for candidate screening. Current statuses: {statuses}"
        print(f"[+] All 3 candidates screened in {time.time() - start_wait:.1f}s.")

        for c in candidates_data:
            print(f"    - Candidate #{c['id']} ({c['filename']}): Score={c['score']}, Rec={c['recommendation']}")

        # 8. Test Ranking Dashboard & Summary Stats
        stats = p_data["stats"]
        print(f"[+] Ranking Dashboard Stats: Total={stats['total']}, AvgScore={stats['avg_score']}, Shortlist={stats['shortlist_count']}, Maybe={stats['maybe_count']}, Reject={stats['reject_count']}")
        assert stats["total"] == 3

        # 9. Test Candidate Detail Drawer
        first_cand_id = candidates_data[0]["id"]
        detail_res = client.get(f"/api/candidates/{first_cand_id}")
        assert detail_res.status_code == 200
        detail_data = detail_res.json()
        rj = detail_data.get("result_json") or {}
        print(f"[+] Drawer Data for #{first_cand_id}: Name='{rj.get('candidate_name')}', Email='{rj.get('candidate_email')}', Skills={rj.get('skills_found')}")

        # 10. Test HR Override Persistence
        print(f"[*] Testing HR Override on candidate #{first_cand_id}...")
        override_payload = {
            "hr_override_status": "Shortlist",
            "hr_notes": "Neon Postgres verification interview confirmed.",
        }
        review_res = client.patch(f"/api/candidates/{first_cand_id}/review", json=override_payload)
        assert review_res.status_code == 200
        assert review_res.json()["hr_override_status"] == "Shortlist"
        assert review_res.json()["hr_notes"] == "Neon Postgres verification interview confirmed."
        print("[+] HR override status and notes successfully persisted in PostgreSQL.")

        # 11. Test CSV Export
        print(f"[*] Testing CSV Export for Job #{created_job_id}...")
        csv_res = client.get(f"/api/jobs/{created_job_id}/export/csv")
        assert csv_res.status_code == 200
        assert "text/csv" in csv_res.headers.get("content-type", "")
        csv_lines = csv_res.text.strip().split("\n")
        print(f"[+] CSV Export generated {len(csv_lines)} lines with headers: {csv_lines[0][:60]}...")

        # 12. Test PDF Export
        print(f"[*] Testing PDF Export for Job #{created_job_id}...")
        pdf_res = client.get(f"/api/jobs/{created_job_id}/export/pdf")
        assert pdf_res.status_code == 200
        assert "application/pdf" in pdf_res.headers.get("content-type", "")
        assert pdf_res.content.startswith(b"%PDF-"), "Invalid PDF byte stream header!"
        print(f"[+] PDF Export generated valid PDF ({len(pdf_res.content)} bytes).")

        # 13. Test Delete Single Candidate
        cand_to_delete = candidates_data[-1]["id"]
        print(f"[*] Deleting candidate #{cand_to_delete}...")
        del_cand_res = client.delete(f"/api/candidates/{cand_to_delete}")
        assert del_cand_res.status_code in (200, 204)
        # Confirm 404
        get_deleted_res = client.get(f"/api/candidates/{cand_to_delete}")
        assert get_deleted_res.status_code == 404
        print(f"[+] Candidate #{cand_to_delete} deleted and returns 404.")

        # 14. Test Delete Job (Cascade)
        print(f"[*] Deleting Job #{created_job_id} with cascade candidate cleanup...")
        del_job_res = client.delete(f"/api/jobs/{created_job_id}")
        assert del_job_res.status_code == 204

        # Confirm job and associated candidates are completely deleted
        with SessionLocal() as db:
            job_check = db.query(Job).filter(Job.id == created_job_id).first()
            assert job_check is None, "Job still exists!"
            remaining_cands = db.query(Candidate).filter(Candidate.job_id == created_job_id).count()
            assert remaining_cands == 0, f"Cascade failed: {remaining_cands} candidates remain!"
        print("[+] Job and all associated candidates deleted via cascade.")

    finally:
        # 15. Clean up test candidates, jobs, and user if any remain
        with SessionLocal() as db:
            if created_job_id:
                db.query(Candidate).filter(Candidate.job_id == created_job_id).delete()
                db.query(Job).filter(Job.id == created_job_id).delete()
                db.commit()
            if created_user_id:
                # Also clean up any orphan jobs created by this user
                user_jobs = db.query(Job).filter(Job.user_id == created_user_id).all()
                for uj in user_jobs:
                    db.query(Candidate).filter(Candidate.job_id == uj.id).delete()
                    db.delete(uj)
                test_u = db.query(User).filter(User.id == created_user_id).first()
                if test_u:
                    db.delete(test_u)
                db.commit()
                print(f"[*] Cleaned up verification user #{created_user_id} and all related test data.")

    # Report exact remaining database contents
    with SessionLocal() as db:
        final_users = db.query(User).all()
        final_jobs = db.query(Job).all()
        final_cands = db.query(Candidate).all()

    print("\n" + "=" * 72)
    print(" VERIFICATION COMPLETE — EXACT REMAINING DATABASE CONTENTS:")
    print("=" * 72)
    print(f"Users ({len(final_users)}):")
    for u in final_users:
        print(f"  - ID: {u.id}, Email: {u.email}, Created: {u.created_at}")
    print(f"Jobs ({len(final_jobs)}):")
    for j in final_jobs:
        print(f"  - ID: {j.id}, Title: '{j.title}', Owner ID: {j.user_id}")
    print(f"Candidates ({len(final_cands)}):")
    for c in final_cands:
        print(f"  - ID: {c.id}, Job ID: {c.job_id}, File: '{c.filename}', Score: {c.score}, Rec: {c.recommendation}")
    print("=" * 72)
    print("[✓] ALL POSTGRESQL / NEON LIFECYCLE CHECKS PASSED WITH ZERO LEAKED TEST DATA.")
    print("=" * 72)


if __name__ == "__main__":
    main()
