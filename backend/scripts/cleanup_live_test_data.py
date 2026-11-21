"""Cleanup utility for live test jobs and candidates.

Connects to the deployed TechWave instance and deletes ONLY jobs
whose title starts with 'TEST - ' (cascading to their candidates).
Safeguards:
- Credentials read from LIVE_EMAIL and LIVE_PASSWORD env vars (or backend/.env).
- Never prints, logs, or saves passwords or session tokens.
- Strict prefix check: refuses to touch jobs without 'TEST - ' prefix.
- Requires --yes or interactive confirmation before deletion.
"""

import argparse
import os
import sys
from pathlib import Path
from typing import List, Tuple

import httpx

try:
    from dotenv import load_dotenv
    load_dotenv()
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

DEFAULT_LIVE_URL = "https://techwave-cv-screener.onrender.com"


def resolve_credentials() -> Tuple[str, str]:
    email = (os.getenv("LIVE_EMAIL") or os.getenv("ADMIN_EMAIL") or "").strip()
    password = (os.getenv("LIVE_PASSWORD") or os.getenv("ADMIN_PASSWORD") or "").strip()
    if not email or not password:
        print("[!] Error: LIVE_EMAIL and LIVE_PASSWORD must be set in environment or backend/.env")
        sys.exit(1)
    return email, password


def cleanup_test_jobs(live_url: str, auto_confirm: bool = False):
    email, password = resolve_credentials()
    client = httpx.Client(base_url=live_url, timeout=30.0, follow_redirects=True)

    print(f"Connecting to live target: {live_url}")
    login_resp = client.post("/api/auth/login", json={"email": email, "password": password})
    if login_resp.status_code != 200:
        print(f"[!] Authentication failed: HTTP {login_resp.status_code}")
        sys.exit(1)
    print("Authentication successful.")

    # Fetch all jobs
    jobs_resp = client.get("/api/jobs")
    if jobs_resp.status_code != 200:
        print(f"[!] Failed to list jobs: HTTP {jobs_resp.status_code}")
        sys.exit(1)

    jobs = jobs_resp.json()
    test_jobs = [j for j in jobs if j.get("title", "").startswith("TEST - ")]

    if not test_jobs:
        print("No test jobs found starting with 'TEST - '. Nothing to clean up.")
        return

    print(f"\nFound {len(test_jobs)} test job(s) eligible for cleanup:")
    for j in test_jobs:
        print(f"  - ID: {j['id']} | Title: '{j['title']}' | Candidates: {j.get('candidate_count', 0)}")

    if not auto_confirm:
        confirm = input("\nAre you sure you want to delete these test jobs and all their candidates? [y/N]: ").strip().lower()
        if confirm != "y":
            print("Cleanup cancelled.")
            return

    deleted_count = 0
    for j in test_jobs:
        del_resp = client.delete(f"/api/jobs/{j['id']}")
        if del_resp.status_code in (200, 204):
            print(f"  [DELETED] Job ID {j['id']} ('{j['title']}')")
            deleted_count += 1
        else:
            print(f"  [ERROR] Failed to delete Job ID {j['id']}: HTTP {del_resp.status_code}")

    print(f"\nCleanup complete: {deleted_count}/{len(test_jobs)} test jobs deleted.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Clean up test jobs starting with 'TEST - ' on live site.")
    parser.add_argument("--url", default=os.getenv("LIVE_URL", DEFAULT_LIVE_URL), help="Live site URL")
    parser.add_argument("--yes", action="store_true", help="Confirm deletion without prompting")
    args = parser.parse_args()

    cleanup_test_jobs(live_url=args.url.rstrip("/"), auto_confirm=args.yes)
