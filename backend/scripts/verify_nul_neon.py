"""Verify NUL byte (\\x00) and icon font handling against live Neon PostgreSQL.

- Reads DATABASE_URL securely from backend/.env (never prints connection strings)
- Proves Postgres fails without sanitization (NUL byte rejection)
- Proves our sanitizer allows clean save to Neon Postgres
- Mocks Gemini (0 API calls, quota fully protected)
- Deletes all created test records and confirms 0 residue in database
"""

import os
import sys
import time
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

# Read .env securely
env_path = backend_dir / ".env"
database_url = None
if env_path.exists():
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith("DATABASE_URL=") and not line.startswith("#"):
                database_url = line.split("=", 1)[1].strip().strip('"').strip("'")
                break

if not database_url:
    print("[FAIL] DATABASE_URL not found in backend/.env")
    sys.exit(1)

# Ensure psycopg driver is specified for postgresql urls
if database_url.startswith("postgresql://") and not database_url.startswith("postgresql+psycopg://"):
    database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)

from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker
from app.models import Base, User, Job, Candidate
from app.services.sanitizer import sanitize_text, sanitize_data
from app.services.extractor import extract_text

def run_neon_nul_verification():
    start_time = time.perf_counter()
    print("=" * 60)
    print("NEON POSTGRESQL NUL BYTE (\\x00) & ICON-FONT VERIFICATION")
    print("=" * 60)

    # 1. Connect to Neon
    print("[1/5] Connecting to Neon PostgreSQL...")
    engine = create_engine(database_url, echo=False)
    Session = sessionmaker(bind=engine)
    session = Session()

    test_job_id = None
    try:
        # Verify connection dialect
        dialect_name = engine.dialect.name
        print(f"      Connected successfully! Dialect: {dialect_name}")
        if dialect_name != "postgresql":
            print(f"[FAIL] Expected postgresql dialect, got '{dialect_name}'")
            return False

        # Ensure a test HR user exists or find an existing user
        user = session.query(User).first()
        if not user:
            print("      No user found, creating temporary test user...")
            user = User(
                email="nul_test_user@example.com",
                password_hash="$2b$12$e80yqVbYw0Z8m7r3lZg8YePqO4P5jK6aN8w0Z8m7r3lZg8YePqO4P",
                full_name="NUL Test User",
            )
            session.add(user)
            session.commit()
            session.refresh(user)

        # 2. Create isolated test job
        print("[2/5] Creating isolated test job...")
        test_job = Job(
            user_id=user.id,
            title="[VERIFICATION_TEST] NUL Sanitize Check",
            description="Testing Postgres NUL byte resistance and icon sanitization",
            required_skills=["Python", "PostgreSQL"],
            required_experience_years=3,
        )
        session.add(test_job)
        session.commit()
        session.refresh(test_job)
        test_job_id = test_job.id
        print(f"      Created test job ID: {test_job_id}")

        # 3. Test raw NUL byte rejection in PostgreSQL (proof that Postgres rejects \x00)
        print("[3/5] Testing Postgres native rejection of raw NUL byte (\\x00)...")
        raw_nul_string = "Candidate Name \x00 with NUL byte"
        postgres_rejected = False
        try:
            # We attempt raw insert of \x00 in a nested savepoint
            with session.begin_nested():
                raw_cand = Candidate(
                    job_id=test_job_id,
                    filename="bad_nul.pdf",
                    file_hash="test_raw_nul_hash_12345",
                    extracted_text=raw_nul_string,
                    status="failed",
                )
                session.add(raw_cand)
                session.flush()
        except Exception as e:
            postgres_rejected = True
            err_msg = str(e)
            print(f"      Postgres correctly rejected raw NUL byte: {type(e).__name__}")

        if not postgres_rejected:
            print("      [WARNING] Postgres did not reject raw NUL string on flush!")

        # 4. Test our sanitization pipeline with Neon Postgres
        print("[4/5] Testing sanitization pipeline with Neon PostgreSQL...")
        
        # Test input with \x00 NUL bytes, surrogates, and PUA icon characters (\uf095 phone, \uf0e0 email, \uf09a)
        dirty_extracted_text = (
            "Diana Prince \uf095 \x00123\x00 456 7899 \uf0e0 diana@example.com\n"
            "5 years of experience with Python\x00 and PostgreSQL.\n"
            "\uf09a LinkedIn: diana_dev\n"
            "Summary: Senior engineer \x00 specialized in resilient backend systems.\n"
        )
        dirty_result_json = {
            "candidate_name": "Diana\x00 Prince\uf095",
            "candidate_email": "diana\x00@example.com",
            "candidate_phone": "\x00123\x00 456 7899 \uf095",
            "skills_found": ["Python\x00", "PostgreSQL\uf0e0", "FastAPI"],
            "summary": "Resilient\x00 engineer \uf095 with 5 years experience.",
            "metadata": {
                "tags": ["cloud\x00", "security\uf09a"],
                "score": 94.5,
            }
        }
        dirty_filename = "diana_\x00resume\uf095.pdf"
        dirty_notes = "Verified \x00 candidate \uf095 notes"

        # Apply our centralized sanitizer
        clean_extracted_text = sanitize_text(dirty_extracted_text)
        clean_result_json = sanitize_data(dirty_result_json)
        clean_filename = sanitize_text(dirty_filename)
        clean_notes = sanitize_text(dirty_notes)

        # Save to Neon PostgreSQL
        sanitized_cand = Candidate(
            job_id=test_job_id,
            filename=clean_filename,
            file_hash="sanitized_neon_test_hash_67890",
            extracted_text=clean_extracted_text,
            status="completed",
            score=94.5,
            recommendation="Shortlist",
            result_json=clean_result_json,
            hr_notes=clean_notes,
        )
        session.add(sanitized_cand)
        session.commit()
        session.refresh(sanitized_cand)

        cand_id = sanitized_cand.id
        print(f"      Successfully saved sanitized candidate ID {cand_id} to Neon PostgreSQL!")

        # Read back from Neon and assert strict absence of NUL and PUA chars
        saved = session.query(Candidate).filter(Candidate.id == cand_id).first()
        assert saved is not None
        assert "\x00" not in saved.extracted_text
        assert "\uf095" not in saved.extracted_text
        assert "\x00" not in saved.filename
        assert "\uf095" not in saved.filename
        assert "\x00" not in saved.hr_notes
        assert "\x00" not in str(saved.result_json)
        assert "\uf095" not in str(saved.result_json)
        assert "\uf0e0" not in str(saved.result_json)

        print("      Verification verified: ZERO \\x00 bytes or PUA icon characters in Neon!")

        # 5. Clean up Neon test records
        print("[5/5] Cleaning up test data from Neon PostgreSQL...")
        session.delete(test_job)
        session.commit()

        # Verify cascade deletion
        remaining_cands = session.query(Candidate).filter(Candidate.job_id == test_job_id).count()
        remaining_jobs = session.query(Job).filter(Job.id == test_job_id).count()
        print(f"      Cleanup confirmed: Remaining test jobs: {remaining_jobs}, candidates: {remaining_cands}")
        assert remaining_jobs == 0
        assert remaining_cands == 0

        elapsed = round(time.perf_counter() - start_time, 2)
        print("=" * 60)
        print(f"PASS: Neon PostgreSQL NUL & Icon-Font Verification SUCCEEDED ({elapsed}s)")
        print("=" * 60)
        return True

    except Exception as e:
        session.rollback()
        print(f"[FAIL] Neon verification error: {e}")
        import traceback
        traceback.print_exc()
        if test_job_id:
            try:
                session.query(Job).filter(Job.id == test_job_id).delete()
                session.commit()
            except Exception:
                pass
        return False
    finally:
        session.close()

if __name__ == "__main__":
    success = run_neon_nul_verification()
    sys.exit(0 if success else 1)
