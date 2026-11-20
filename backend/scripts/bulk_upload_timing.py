"""Bulk upload performance timing test.

Uploads all 10 sample CVs simultaneously in a single HTTP multipart request
to POST /api/jobs/{job_id}/candidates/upload and records exact end-to-end timing.
"""

import os
import sys
import time
import httpx

BASE_URL = "http://127.0.0.1:8000/api"

SAMPLE_FILES = [
    "alice_fullstack_lead.docx",
    "bob_frontend_react.pdf",
    "charlie_junior_python.docx",
    "david_marketing_specialist.pdf",
    "elena_backend_senior.pdf",
    "empty.pdf",
    "eva_prompt_injection.pdf",
    "fake.pdf",
    "password_protected.pdf",
    "scanned_image.pdf",
]


def run_bulk_upload_timing():
    print("=" * 78)
    print(" AI CV SCREENER — BULK UPLOAD CONCURRENCY & TIMING BENCHMARK")
    print("=" * 78)

    sample_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "sample_cvs"))

    # Verify all 10 files exist
    for f in SAMPLE_FILES:
        p = os.path.join(sample_dir, f)
        if not os.path.isfile(p):
            print(f"Error: Missing file {p}")
            return

    client = httpx.Client(base_url=BASE_URL, timeout=120.0)

    # 1. Authenticate via direct DB user token or seed login
    # Let's read user 1 and generate token
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
    from app.config import get_settings
    from app.security import create_access_token
    from app.database import SessionLocal
    from app.models import User

    db = SessionLocal()
    user = db.query(User).first()
    if not user:
        print("Error: No user found in database.")
        db.close()
        return
    settings = get_settings()
    token = create_access_token(user.id, settings)
    db.close()

    client.cookies.set("access_token", token)
    print(f"Authenticated as User ID {user.id} ({user.email})")

    # 2. Create a clean job opening for this timing benchmark
    job_payload = {
        "title": "Bulk Timing Benchmark AI Role",
        "description": "Benchmark evaluation role requiring React, FastAPI, Python, Docker, ML",
        "required_skills": ["React", "FastAPI", "Python", "Docker", "Machine Learning"],
        "required_experience_years": 5,
    }
    r_job = client.post("/jobs", json=job_payload)
    if r_job.status_code != 201:
        print("Failed to create test job:", r_job.status_code, r_job.text)
        return
    job_id = r_job.json()["id"]
    print(f"Created dedicated test job ID: {job_id}")

    # 3. Assemble multipart payload with all 10 files
    files_payload = []
    open_handles = []
    try:
        for fname in SAMPLE_FILES:
            fpath = os.path.join(sample_dir, fname)
            mime = "application/pdf" if fname.endswith(".pdf") else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            fh = open(fpath, "rb")
            open_handles.append(fh)
            files_payload.append(("files", (fname, fh.read(), mime)))

        print(f"\nSubmitting {len(files_payload)} files in single multipart POST request...")
        print(f"Target Endpoint: POST /api/jobs/{job_id}/candidates/upload")
        print("-" * 78)

        # 4. Measure end-to-end timing
        start_time = time.time()
        res = client.post(f"/jobs/{job_id}/candidates/upload", files=files_payload)
        total_duration = time.time() - start_time

        print(f"Upload Complete! HTTP Status: {res.status_code}")
        print(f"TOTAL END-TO-END TIME FOR 10 CVs: {total_duration:.2f} seconds")
        print("=" * 78)

        if res.status_code == 200:
            data = res.json()
            print(f"Processed: {data.get('processed_count')} | Failed: {data.get('failed_count')} | Cached: {data.get('cached_count')}")
            print("\nPer-file Results:")
            print(f"{'Filename':<35}{'Status':<12}{'Score':<8}{'Verdict / Error'}")
            print("-" * 78)
            for c in data.get("candidates", []):
                score_str = f"{c.get('score'):.1f}" if c.get("score") is not None else "—"
                verdict_or_err = c.get("recommendation") or c.get("error") or "—"
                print(f"{c.get('filename'):<35}{c.get('status'):<12}{score_str:<8}{verdict_or_err}")
            print("=" * 78)
        else:
            print("Error response:", res.text)

    finally:
        for fh in open_handles:
            fh.close()


if __name__ == "__main__":
    run_bulk_upload_timing()
