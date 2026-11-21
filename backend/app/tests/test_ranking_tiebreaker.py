"""Unit tests for candidate ranking tiebreaker across API, table, and export endpoints.

Tiebreaker rules:
1. Final Score (descending)
2. Skills Coverage (descending)
3. Years of Experience (descending)
4. Candidate Name (alphabetical / ascending)
"""

import csv
import io
import pytest
from fastapi.testclient import TestClient

from app.models import Candidate, Job, User
from app.security import hash_password
from app.tests.conftest import TestingSession


def test_ranking_tiebreaker_order(client: TestClient):
    db_session = TestingSession()
    try:
        # 1. Create user and job
        user = User(email="recruiter_tiebreaker@example.com", password_hash=hash_password("password123456"))
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)

        job = Job(
            user_id=user.id,
            title="Software Engineer - Tiebreaker Test",
            description="Testing tiebreaker ordering logic",
            required_skills=["React", "FastAPI", "Docker"],
            required_experience_years=3,
        )
        db_session.add(job)
        db_session.commit()
        db_session.refresh(job)

        # 2. Add candidates with controlled scores, skills, years, and names:
        # Cand 1: Highest score (95) -> should rank #1
        c1 = Candidate(
            job_id=job.id,
            filename="zara.pdf",
            file_hash="hash_c1",
            score=95.0,
            recommendation="Shortlist",
            status="completed",
            result_json={
                "candidate_name": "Zara HighScore",
                "skills_found": ["React"],
                "score_breakdown": {"matched_skills": ["React"]},
                "years_of_experience": 1.0,
            },
        )
        # Cand 2: Score 90, 2 skills, 3.0 yrs, name "Charlie" -> lowest skills among 90s
        c2 = Candidate(
            job_id=job.id,
            filename="charlie.pdf",
            file_hash="hash_c2",
            score=90.0,
            recommendation="Shortlist",
            status="completed",
            result_json={
                "candidate_name": "Charlie TwoSkills",
                "skills_found": ["React", "FastAPI"],
                "score_breakdown": {"matched_skills": ["React", "FastAPI"]},
                "years_of_experience": 3.0,
            },
        )
        # Cand 3: Score 90, 3 skills, 2.0 yrs, name "Alice" -> 3 skills, lower years than Bob & David
        c3 = Candidate(
            job_id=job.id,
            filename="alice.pdf",
            file_hash="hash_c3",
            score=90.0,
            recommendation="Shortlist",
            status="completed",
            result_json={
                "candidate_name": "Alice ThreeSkillsLowYears",
                "skills_found": ["React", "FastAPI", "Docker"],
                "score_breakdown": {"matched_skills": ["React", "FastAPI", "Docker"]},
                "years_of_experience": 2.0,
            },
        )
        # Cand 4: Score 90, 3 skills, 5.0 yrs, name "David" -> 3 skills, 5 yrs, name starts with D
        c4 = Candidate(
            job_id=job.id,
            filename="david.pdf",
            file_hash="hash_c4",
            score=90.0,
            recommendation="Shortlist",
            status="completed",
            result_json={
                "candidate_name": "David ThreeSkillsHighYears",
                "skills_found": ["React", "FastAPI", "Docker"],
                "score_breakdown": {"matched_skills": ["React", "FastAPI", "Docker"]},
                "years_of_experience": 5.0,
            },
        )
        # Cand 5: Score 90, 3 skills, 5.0 yrs, name "Bob" -> ties with David on score, skills, years; name 'B' < 'D'
        c5 = Candidate(
            job_id=job.id,
            filename="bob.pdf",
            file_hash="hash_c5",
            score=90.0,
            recommendation="Shortlist",
            status="completed",
            result_json={
                "candidate_name": "Bob ThreeSkillsHighYears",
                "skills_found": ["React", "FastAPI", "Docker"],
                "score_breakdown": {"matched_skills": ["React", "FastAPI", "Docker"]},
                "years_of_experience": 5.0,
            },
        )
        # Cand 6: Failed / None score -> should rank last
        c6 = Candidate(
            job_id=job.id,
            filename="failed.pdf",
            file_hash="hash_c6",
            score=None,
            recommendation=None,
            status="failed",
            error_message="Corrupted file",
            result_json={},
        )

        db_session.add_all([c1, c2, c3, c4, c5, c6])
        db_session.commit()

        # 3. Log in as user
        login_res = client.post(
            "/api/auth/login",
            json={"email": "recruiter_tiebreaker@example.com", "password": "password123456"},
        )
        assert login_res.status_code == 200

        # 4. Test Candidate Listing API with sort_by=score&order=desc
        res = client.get(
            f"/api/jobs/{job.id}/candidates?sort_by=score&order=desc&paginate=false"
        )
        assert res.status_code == 200
        items = res.json()
        names = [i.get("candidate_name") or i.get("filename") for i in items]

        expected_order = [
            "Zara HighScore",               # Score 95
            "Bob ThreeSkillsHighYears",      # Score 90, 3 skills, 5.0 yrs, name 'Bob'
            "David ThreeSkillsHighYears",    # Score 90, 3 skills, 5.0 yrs, name 'David'
            "Alice ThreeSkillsLowYears",     # Score 90, 3 skills, 2.0 yrs
            "Charlie TwoSkills",             # Score 90, 2 skills, 3.0 yrs
            "failed.pdf",                    # Score None
        ]
        assert names == expected_order

        # 5. Test CSV Export ordering
        csv_res = client.get(f"/api/jobs/{job.id}/export/csv")
        assert csv_res.status_code == 200
        assert "text/csv" in csv_res.headers["content-type"]
        reader = list(csv.DictReader(io.StringIO(csv_res.text)))
        csv_names = [row["Name"] for row in reader]
        assert csv_names == expected_order

        # 6. Test PDF Export succeeds
        pdf_res = client.get(f"/api/jobs/{job.id}/export/pdf")
        assert pdf_res.status_code == 200
        assert "application/pdf" in pdf_res.headers["content-type"]
    finally:
        db_session.close()
