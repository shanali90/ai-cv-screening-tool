"""Demo data seeder service for pre-populating jobs and candidates."""

from datetime import datetime, timezone
import hashlib
from sqlalchemy.orm import Session

from app.models import Candidate, Job, User
from app.services.scoring import score_to_recommendation


def seed_demo_records(db: Session, user: User) -> dict:
    """Seed realistic jobs and candidates for the given user.

    Returns a summary dict with counts of created jobs and candidates.
    """
    created_jobs = 0
    created_candidates = 0

    # Job 1: ML-Heavy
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
        created_jobs += 1

    # Job 2: Backend Software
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
        created_jobs += 1

    cands_job_1 = [
        {
            "filename": "alice_fullstack_lead.docx",
            "name": "Alice Cooper",
            "email": "alice.cooper@example.com",
            "phone": "+1 555-0101",
            "years": 6,
            "score": 89.4,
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
        is_new = False
        if not cand:
            cand = Candidate(job_id=job_ml.id, filename=c_data["filename"], file_hash=h)
            db.add(cand)
            is_new = True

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
                "overall_impression": c_data["score"],
                "ml_bonus": 10.0 if c_data["has_ml"] else 0.0,
            },
            "reasoning": f"Sample candidate profile evaluated against {job_ml.title} role criteria.",
            "suspicious_content": False,
            "prompt_injection_flag": False,
        }
        if is_new:
            created_candidates += 1

    cands_job_2 = [
        {
            "filename": "fiona_systems_architect.pdf",
            "name": "Fiona Gallagher",
            "email": "fiona.gallagher@example.com",
            "phone": "+1 555-0201",
            "years": 8,
            "score": 92.5,
            "skills": ["Python", "PostgreSQL", "Docker", "Redis", "Kubernetes"],
            "missing": [],
            "has_ml": False,
            "ml_projects": [],
            "override": None,
            "notes": None,
        },
        {
            "filename": "george_devops_backend.pdf",
            "name": "George Costanza",
            "email": "george.costanza@example.com",
            "phone": "+1 555-0202",
            "years": 5,
            "score": 76.0,
            "skills": ["Python", "Docker", "Kubernetes"],
            "missing": ["PostgreSQL", "Redis"],
            "has_ml": False,
            "ml_projects": [],
            "override": "Maybe",
            "notes": "Strong DevOps background, needs deeper PostgreSQL query tuning assessment.",
        },
        {
            "filename": "hannah_junior_dev.pdf",
            "name": "Hannah Abbott",
            "email": "hannah.abbott@example.com",
            "phone": "+1 555-0203",
            "years": 2,
            "score": 54.0,
            "skills": ["Python", "PostgreSQL"],
            "missing": ["Docker", "Redis", "Kubernetes"],
            "has_ml": False,
            "ml_projects": [],
            "override": None,
            "notes": None,
        },
        {
            "filename": "ian_sales_rep.pdf",
            "name": "Ian Malcolm",
            "email": "ian.malcolm@example.com",
            "phone": "+1 555-0204",
            "years": 5,
            "score": 22.0,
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
        is_new = False
        if not cand:
            cand = Candidate(job_id=job_be.id, filename=c_data["filename"], file_hash=h)
            db.add(cand)
            is_new = True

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
                "overall_impression": c_data["score"],
                "ml_bonus": 0.0,
            },
            "reasoning": f"Sample candidate profile evaluated against {job_be.title} role criteria.",
            "suspicious_content": False,
            "prompt_injection_flag": False,
        }
        if is_new:
            created_candidates += 1

    db.commit()
    return {"jobs": created_jobs, "candidates": created_candidates}
