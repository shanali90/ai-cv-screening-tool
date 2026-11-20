"""Clean, reproducible demo seed script for Techwave CV Screener.

Seeds the database with:
- Recruiter account (from CLI arguments or environment variables, minimum 10 chars)
- 2 realistic job openings (1 ML-heavy, 1 general software)
- 4-5 candidates per job with realistic scores, sub-scores, ML projects, and HR overrides
"""

import argparse
from datetime import datetime, timezone
import hashlib
import os
import sys

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy.orm import Session
from app.database import SessionLocal, init_db
from app.models import Candidate, Job, User
from app.security import hash_password
from app.services.scoring import score_to_recommendation


def parse_args():
    parser = argparse.ArgumentParser(description="Seed demo data for Techwave CV Screener")
    parser.add_argument(
        "--email",
        type=str,
        default=os.getenv("SEED_EMAIL", "hr@techwave.com"),
        help="Recruiter login email (default: hr@techwave.com)",
    )
    parser.add_argument(
        "--password",
        type=str,
        default=os.getenv("SEED_PASSWORD", ""),
        help="Recruiter login password (min 10 characters). If omitted, prompts securely.",
    )
    return parser.parse_args()


def get_credentials(args):
    email = args.email.strip()
    password = args.password.strip()

    if not password:
        # Check environment variable again
        password = os.getenv("SEED_PASSWORD", "").strip()

    while not password or len(password) < 10:
        if password and len(password) < 10:
            print("Error: Password must be at least 10 characters long.")
        try:
            import getpass
            password = getpass.getpass(f"Enter password for '{email}' (min 10 characters): ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nAborted.")
            sys.exit(1)

    return email, password


def seed():
    args = parse_args()
    email, password = get_credentials(args)

    print("=" * 68)
    print(" TECHWAVE CV SCREENER — DEMO ENVIRONMENT SEEDER")
    print("=" * 68)

    # Initialize tables and schema columns
    init_db()

    db: Session = SessionLocal()
    try:
        # 1. Create or update user
        user = db.query(User).filter(User.email == email).first()
        if not user:
            user = User(email=email, password_hash=hash_password(password))
            db.add(user)
            db.commit()
            db.refresh(user)
            print(f"[+] Created user: {user.email} (ID: {user.id})")
        else:
            user.password_hash = hash_password(password)
            db.commit()
            print(f"[*] Updated existing user credentials for: {user.email} (ID: {user.id})")

        # 2. Check / create Job 1: ML-heavy
        job_ml = db.query(Job).filter(Job.user_id == user.id, Job.title == "Lead Full-Stack AI Engineer").first()
        if not job_ml:
            job_ml = Job(
                user_id=user.id,
                title="Lead Full-Stack AI Engineer",
                description=(
                    "Lead the engineering of high-scale web platforms integrating modern AI and cloud services. "
                    "Requires deep hands-on expertise with React, FastAPI, PostgreSQL, Docker, and PyTorch."
                ),
                required_skills=["React", "FastAPI", "PostgreSQL", "Docker", "PyTorch"],
                required_experience_years=5,
                version=1,
            )
            db.add(job_ml)
            db.commit()
            db.refresh(job_ml)
            print(f"[+] Created Job 1: {job_ml.title} (ID: {job_ml.id})")
        else:
            print(f"[*] Found Job 1: {job_ml.title} (ID: {job_ml.id})")

        # 3. Check / create Job 2: General Backend Software
        job_be = db.query(Job).filter(Job.user_id == user.id, Job.title == "Senior Backend Infrastructure Engineer").first()
        if not job_be:
            job_be = Job(
                user_id=user.id,
                title="Senior Backend Infrastructure Engineer",
                description=(
                    "Architect and scale core microservices, caching layers, and database clusters. "
                    "Requires mastery of Python, PostgreSQL, Docker, Redis, Kubernetes, and Linux systems."
                ),
                required_skills=["Python", "PostgreSQL", "Docker", "Redis", "Kubernetes"],
                required_experience_years=4,
                version=1,
            )
            db.add(job_be)
            db.commit()
            db.refresh(job_be)
            print(f"[+] Created Job 2: {job_be.title} (ID: {job_be.id})")
        else:
            print(f"[*] Found Job 2: {job_be.title} (ID: {job_be.id})")

        # 4. Seed Candidates for Job 1 (ML-Heavy)
        cands_job_1 = [
            {
                "filename": "alice_fullstack_lead.docx",
                "name": "Alice Cooper",
                "email": "alice.cooper@example.com",
                "phone": "+1 555-0101",
                "years": 6,
                "score": 89.4,
                "rec": "Shortlist",
                "skills": ["React", "FastAPI", "PostgreSQL", "Docker", "PyTorch"],
                "missing": [],
                "has_ml": True,
                "ml_projects": [
                    {
                        "name": "Production AI Model Serving Gateway",
                        "tools": ["PyTorch", "FastAPI", "Docker", "Triton"],
                        "what_it_did": "Built high-throughput GPU model serving endpoint with dynamic batching.",
                        "real_world_impact": "Reduced inference latency by 45% while serving 12M monthly queries.",
                        "quality_rating": 5,
                        "relevance_to_job": "Directly matches the required AI platform lead responsibilities.",
                    }
                ],
                "override": None,
                "notes": None,
            },
            {
                "filename": "elena_backend_senior.pdf",
                "name": "Elena Rostova",
                "email": "elena.rostova@example.com",
                "phone": "+1 555-0105",
                "years": 7,
                "score": 81.2,
                "rec": "Shortlist",
                "skills": ["FastAPI", "PostgreSQL", "Docker"],
                "missing": ["PyTorch"],
                "has_ml": False,
                "ml_projects": [],
                "override": "Shortlist",
                "notes": "Strong systems lead. HR recommends interview despite lack of deep PyTorch modeling.",
            },
            {
                "filename": "bob_frontend_react.pdf",
                "name": "Bob Vance",
                "email": "bob.vance@example.com",
                "phone": "+1 555-0102",
                "years": 3.5,
                "score": 58.2,
                "rec": "Maybe",
                "skills": ["React"],
                "missing": ["FastAPI", "PyTorch"],
                "has_ml": False,
                "ml_projects": [],
                "override": None,
                "notes": None,
            },
            {
                "filename": "charlie_junior_python.docx",
                "name": "Charlie Brown",
                "email": "charlie.brown@example.com",
                "phone": "+1 555-0103",
                "years": 1,
                "score": 51.0,
                "rec": "Maybe",
                "skills": ["FastAPI"],
                "missing": ["React", "PyTorch", "Docker"],
                "has_ml": False,
                "ml_projects": [],
                "override": None,
                "notes": None,
            },
            {
                "filename": "david_marketing_specialist.pdf",
                "name": "David Miller",
                "email": "david.miller@example.com",
                "phone": "+1 555-0104",
                "years": 7,
                "score": 18.5,
                "rec": "Reject",
                "skills": [],
                "missing": ["React", "FastAPI", "PostgreSQL", "Docker", "PyTorch"],
                "has_ml": False,
                "ml_projects": [],
                "override": None,
                "notes": None,
            },
        ]

        for c_data in cands_job_1:
            h = hashlib.sha256(f"{job_ml.id}:{c_data['filename']}".encode()).hexdigest()
            cand = db.query(Candidate).filter(Candidate.job_id == job_ml.id, Candidate.file_hash == h).first()
            if not cand:
                cand = Candidate(job_id=job_ml.id, filename=c_data["filename"], file_hash=h)
                db.add(cand)

            cand.status = "completed"
            cand.score = c_data["score"]
            cand.recommendation = score_to_recommendation(c_data["score"])
            cand.hr_override_status = c_data["override"]
            cand.hr_notes = c_data["notes"]
            if c_data["override"]:
                cand.reviewed_by_id = user.id
                cand.reviewed_at = datetime.now(timezone.utc)

            cand.result_json = {
                "candidate_name": c_data["name"],
                "candidate_email": c_data["email"],
                "candidate_phone": c_data["phone"],
                "years_of_experience": c_data["years"],
                "skills_found": c_data["skills"],
                "missing_skills": c_data["missing"],
                "match_score": c_data["score"],
                "has_ml_work": c_data["has_ml"],
                "ml_projects": c_data["ml_projects"],
                "score_breakdown": {
                    "final_score": c_data["score"],
                    "recommendation": cand.recommendation,
                    "skills_match": c_data["score"] + 2,
                    "experience_relevance": c_data["score"] - 3,
                    "education_fit": 80.0,
                    "overall_relevance": c_data["score"],
                    "ml_project_quality": 95.0 if c_data["has_ml"] else None,
                    "matched_skills": c_data["skills"],
                    "missing_skills": c_data["missing"],
                },
                "job_version": 1,
            }
            cand.extracted_text = f"Sample resume content for {c_data['name']} ({c_data['filename']})"
            db.commit()

        print(f"[+] Seeded {len(cands_job_1)} candidates for Job 1 ({job_ml.title})")

        # 5. Seed Candidates for Job 2 (Senior Backend)
        cands_job_2 = [
            {
                "filename": "elena_backend_senior.pdf",
                "name": "Elena Rostova",
                "email": "elena.rostova@example.com",
                "phone": "+1 555-0105",
                "years": 7,
                "score": 88.5,
                "rec": "Shortlist",
                "skills": ["Python", "PostgreSQL", "Docker", "Redis"],
                "missing": ["Kubernetes"],
                "has_ml": False,
                "ml_projects": [],
                "override": "Shortlist",
                "notes": "Verified backend architectural credentials. Scheduled for final interview.",
            },
            {
                "filename": "marcus_systems_engineer.pdf",
                "name": "Marcus Aurelius",
                "email": "marcus.aurelius@example.com",
                "phone": "+1 555-0107",
                "years": 5,
                "score": 76.5,
                "rec": "Shortlist",
                "skills": ["Python", "PostgreSQL", "Docker", "Linux"],
                "missing": ["Redis"],
                "has_ml": False,
                "ml_projects": [],
                "override": None,
                "notes": None,
            },
            {
                "filename": "frank_devops_junior.pdf",
                "name": "Frank Wright",
                "email": "frank.wright@example.com",
                "phone": "+1 555-0108",
                "years": 2,
                "score": 62.0,
                "rec": "Maybe",
                "skills": ["Docker", "Linux"],
                "missing": ["Python", "PostgreSQL", "Redis"],
                "has_ml": False,
                "ml_projects": [],
                "override": None,
                "notes": None,
            },
            {
                "filename": "sarah_sales_lead.pdf",
                "name": "Sarah Connor",
                "email": "sarah.connor@example.com",
                "phone": "+1 555-0109",
                "years": 8,
                "score": 21.0,
                "rec": "Reject",
                "skills": [],
                "missing": ["Python", "PostgreSQL", "Docker", "Redis", "Kubernetes"],
                "has_ml": False,
                "ml_projects": [],
                "override": None,
                "notes": None,
            },
        ]

        for c_data in cands_job_2:
            h = hashlib.sha256(f"{job_be.id}:{c_data['filename']}".encode()).hexdigest()
            cand = db.query(Candidate).filter(Candidate.job_id == job_be.id, Candidate.file_hash == h).first()
            if not cand:
                cand = Candidate(job_id=job_be.id, filename=c_data["filename"], file_hash=h)
                db.add(cand)

            cand.status = "completed"
            cand.score = c_data["score"]
            cand.recommendation = score_to_recommendation(c_data["score"])
            cand.hr_override_status = c_data["override"]
            cand.hr_notes = c_data["notes"]
            if c_data["override"]:
                cand.reviewed_by_id = user.id
                cand.reviewed_at = datetime.now(timezone.utc)

            cand.result_json = {
                "candidate_name": c_data["name"],
                "candidate_email": c_data["email"],
                "candidate_phone": c_data["phone"],
                "years_of_experience": c_data["years"],
                "skills_found": c_data["skills"],
                "missing_skills": c_data["missing"],
                "match_score": c_data["score"],
                "has_ml_work": c_data["has_ml"],
                "ml_projects": c_data["ml_projects"],
                "score_breakdown": {
                    "final_score": c_data["score"],
                    "recommendation": cand.recommendation,
                    "skills_match": c_data["score"] + 1,
                    "experience_relevance": c_data["score"] - 2,
                    "education_fit": 80.0,
                    "overall_relevance": c_data["score"],
                    "ml_project_quality": None,
                    "matched_skills": c_data["skills"],
                    "missing_skills": c_data["missing"],
                },
                "job_version": 1,
            }
            cand.extracted_text = f"Sample resume content for {c_data['name']} ({c_data['filename']})"
            db.commit()

        print(f"[+] Seeded {len(cands_job_2)} candidates for Job 2 ({job_be.title})")
        print("=" * 68)
        print("DEMO SEED COMPLETED SUCCESSFULLY.")
        print(f"Login Email: {email}")
        print("=" * 68)

    finally:
        db.close()


if __name__ == "__main__":
    seed()
