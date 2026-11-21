"""Unit and integration tests for candidate comparison endpoint (/api/candidates/compare)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Candidate, Job, User
from app.tests.conftest import TestingSession, create_authenticated_client, register_user, login_user


def _seed_candidate(
    db: Session,
    job_id: int,
    filename: str,
    name: str,
    score: float,
    recommendation: str,
) -> Candidate:
    """Helper to insert a candidate directly with standard mock JSON."""
    cand = Candidate(
        job_id=job_id,
        filename=filename,
        file_hash=f"hash_{filename}",
        status="completed",
        score=score,
        recommendation=recommendation,
        extracted_text=f"{name} resume text",
        result_json={
            "candidate_name": name,
            "candidate_email": f"{name.lower().replace(' ', '.')}@example.com",
            "years_of_experience": 5.0,
            "skills_found": ["Python", "FastAPI"],
            "missing_skills": ["Docker"],
            "score_breakdown": {
                "skills_match": 85.0,
                "experience_relevance": 80.0,
                "education_fit": 75.0,
                "overall_relevance": 85.0,
                "final_score": score,
                "recommendation": recommendation,
            },
            "key_strengths": ["Strong Python experience"],
            "concerns": ["Missing Docker"],
        },
    )
    db.add(cand)
    db.commit()
    db.refresh(cand)
    return cand


def _create_test_job(db: Session, user_id: int, title: str = "Software Engineer") -> Job:
    """Helper to create a Job with all required fields."""
    job = Job(
        title=title,
        description=f"Job description for {title}",
        required_skills=["Python", "FastAPI"],
        required_experience_years=3.0,
        user_id=user_id,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def test_compare_candidates_same_job_success(client: TestClient):
    """a. Compare 2 candidates from same job -> 200 with full data."""
    auth_client = create_authenticated_client(client, email="same_job@example.com")
    db: Session = TestingSession()
    try:
        user = db.query(User).filter(User.email == "same_job@example.com").first()
        job = _create_test_job(db, user.id, title="Senior Backend Engineer")

        cand1 = _seed_candidate(db, job.id, "alice.pdf", "Alice Smith", 88.0, "Shortlist")
        cand2 = _seed_candidate(db, job.id, "bob.pdf", "Bob Jones", 76.0, "Shortlist")

        # Test both query param array styles (?ids=1&ids=2 and ?ids=1,2)
        resp1 = auth_client.get(f"/api/candidates/compare?ids={cand1.id}&ids={cand2.id}")
        assert resp1.status_code == 200, resp1.text
        data1 = resp1.json()
        assert len(data1) == 2
        assert data1[0]["id"] == cand1.id
        assert data1[0]["job_id"] == job.id
        assert data1[0]["job_title"] == "Senior Backend Engineer"
        assert data1[0]["score"] == 88.0
        assert data1[0]["result_json"]["candidate_name"] == "Alice Smith"
        assert data1[1]["id"] == cand2.id
        assert data1[1]["score"] == 76.0

        resp2 = auth_client.get(f"/api/candidates/compare?ids={cand1.id},{cand2.id}")
        assert resp2.status_code == 200
        assert len(resp2.json()) == 2
    finally:
        db.close()


def test_compare_candidates_different_jobs_400(client: TestClient):
    """b. Compare 2 candidates from DIFFERENT jobs -> 400 with expected error message."""
    auth_client = create_authenticated_client(client, email="diff_jobs@example.com")
    db: Session = TestingSession()
    try:
        user = db.query(User).filter(User.email == "diff_jobs@example.com").first()
        job1 = _create_test_job(db, user.id, title="Backend Engineer")
        job2 = _create_test_job(db, user.id, title="Frontend Engineer")

        cand1 = _seed_candidate(db, job1.id, "c1.pdf", "Candidate One", 82.0, "Shortlist")
        cand2 = _seed_candidate(db, job2.id, "c2.pdf", "Candidate Two", 79.0, "Shortlist")

        resp = auth_client.get(f"/api/candidates/compare?ids={cand1.id}&ids={cand2.id}")
        assert resp.status_code == 400, resp.text
        body = resp.json()
        error_msg = body.get("detail") or body.get("error", {}).get("message")
        assert "All candidates compared must belong to the same job" in str(error_msg)
    finally:
        db.close()


def test_compare_candidates_invalid_count_400(client: TestClient):
    """c. Compare 1 candidate or 4 candidates -> 400."""
    auth_client = create_authenticated_client(client, email="count_test@example.com")
    db: Session = TestingSession()
    try:
        user = db.query(User).filter(User.email == "count_test@example.com").first()
        job = _create_test_job(db, user.id, title="Data Scientist")

        c1 = _seed_candidate(db, job.id, "c1.pdf", "Cand 1", 90.0, "Shortlist")
        c2 = _seed_candidate(db, job.id, "c2.pdf", "Cand 2", 80.0, "Shortlist")
        c3 = _seed_candidate(db, job.id, "c3.pdf", "Cand 3", 70.0, "Maybe")
        c4 = _seed_candidate(db, job.id, "c4.pdf", "Cand 4", 60.0, "Maybe")

        # 1 candidate -> 400
        resp_1 = auth_client.get(f"/api/candidates/compare?ids={c1.id}")
        assert resp_1.status_code == 400

        # 4 candidates -> 400
        resp_4 = auth_client.get(f"/api/candidates/compare?ids={c1.id}&ids={c2.id}&ids={c3.id}&ids={c4.id}")
        assert resp_4.status_code == 400

        # Duplicate candidate IDs -> 400
        resp_dup = auth_client.get(f"/api/candidates/compare?ids={c1.id}&ids={c1.id}")
        assert resp_dup.status_code == 400

        # 3 candidates (valid maximum) -> 200
        resp_3 = auth_client.get(f"/api/candidates/compare?ids={c1.id}&ids={c2.id}&ids={c3.id}")
        assert resp_3.status_code == 200
        assert len(resp_3.json()) == 3
    finally:
        db.close()


def test_compare_candidates_another_user_404_or_403(client: TestClient):
    """d. Compare candidate belonging to another user -> 404 / 403."""
    user1_client = create_authenticated_client(client, email="owner1@example.com")
    register_user(client, email="owner2@example.com")

    db: Session = TestingSession()
    try:
        user1 = db.query(User).filter(User.email == "owner1@example.com").first()
        user2 = db.query(User).filter(User.email == "owner2@example.com").first()

        job1 = _create_test_job(db, user1.id, title="Job User 1")
        job2 = _create_test_job(db, user2.id, title="Job User 2")

        cand1 = _seed_candidate(db, job1.id, "u1_c1.pdf", "User 1 Cand 1", 85.0, "Shortlist")
        cand2 = _seed_candidate(db, job1.id, "u1_c2.pdf", "User 1 Cand 2", 80.0, "Shortlist")
        cand_foreign = _seed_candidate(db, job2.id, "u2_c1.pdf", "User 2 Cand 1", 95.0, "Shortlist")

        # User 1 compares their candidate with User 2's candidate
        resp = user1_client.get(f"/api/candidates/compare?ids={cand1.id}&ids={cand_foreign.id}")
        assert resp.status_code in (403, 404), f"Expected 403 or 404, got {resp.status_code}: {resp.text}"

        # User 1 compares two candidates belonging entirely to User 2
        cand_foreign2 = _seed_candidate(db, job2.id, "u2_c2.pdf", "User 2 Cand 2", 90.0, "Shortlist")
        resp_foreign_only = user1_client.get(f"/api/candidates/compare?ids={cand_foreign.id}&ids={cand_foreign2.id}")
        assert resp_foreign_only.status_code in (403, 404), resp_foreign_only.text
    finally:
        db.close()
