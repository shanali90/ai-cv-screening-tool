"""Phase 3 automated tests: HR review, CSV/PDF export, pagination, stats, security."""

from datetime import datetime
import io
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select

from app.models import Candidate, Job, User
from app.tests.conftest import TestingSession, DEFAULT_TEST_PASSWORD


@pytest.fixture
def db():
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()


def _create_user_and_auth(client: TestClient, email: str = "recruiter@phase3.com") -> TestClient:
    """Register and log in a user, returning the authenticated client."""
    client.post(
        "/api/auth/register",
        json={"email": email, "password": DEFAULT_TEST_PASSWORD},
    )
    login_res = client.post(
        "/api/auth/login",
        json={"email": email, "password": DEFAULT_TEST_PASSWORD},
    )
    assert login_res.status_code == 200
    return client


def _create_sample_job(auth_client: TestClient, title: str = "Senior AI Engineer") -> int:
    res = auth_client.post(
        "/api/jobs",
        json={
            "title": title,
            "description": "Develop and deploy advanced machine learning models.",
            "required_skills": ["Python", "PyTorch", "FastAPI"],
            "required_experience_years": 4,
        },
    )
    assert res.status_code == 201
    return res.json()["id"]


def _create_sample_candidate(
    db,
    job_id: int,
    filename: str = "alice_cv.pdf",
    score: float = 85.0,
    recommendation: str = "Shortlist",
    has_ml: bool = True,
    name: str = "Alice Cooper",
    email: str = "=formula@hack.com",  # Test formula injection
) -> Candidate:
    cand = Candidate(
        job_id=job_id,
        filename=filename,
        file_hash=f"hash_{filename}_{score}",
        extracted_text="Resume text with Python and ML experience.",
        status="completed",
        score=score,
        recommendation=recommendation,
        result_json={
            "candidate_name": name,
            "candidate_email": email,
            "candidate_phone": "+1-555-0199",
            "years_of_experience": 5.0,
            "skills_found": ["Python", "PyTorch", "FastAPI"],
            "missing_skills": [],
            "summary": "Experienced AI engineer with extensive production deployments.",
            "key_strengths": ["Strong deep learning background", "Production API experience"],
            "has_ml_work": has_ml,
            "model_used": "gemini-3-flash-preview",
            "score_breakdown": {
                "skills_match": 90.0,
                "experience_relevance": 85.0,
                "education_fit": 80.0,
                "overall_relevance": 85.0,
                "final_score": score,
                "recommendation": recommendation,
                "matched_skills": ["Python", "PyTorch", "FastAPI"],
                "missing_skills": [],
            },
        },
    )
    db.add(cand)
    db.commit()
    db.refresh(cand)
    return cand


# ── Test HR Review Override ─────────────────────────────────────────────────

def test_hr_review_override_success(client: TestClient, db):
    auth_client = _create_user_and_auth(client, "hr_review@test.com")
    job_id = _create_sample_job(auth_client)
    cand = _create_sample_candidate(db, job_id, score=82.0, recommendation="Shortlist")

    # Override to Maybe with note
    res = auth_client.patch(
        f"/api/candidates/{cand.id}/review",
        json={"hr_override_status": "Maybe", "hr_notes": "Needs technical screening first."},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["recommendation"] == "Shortlist"  # AI recommendation untouched!
    assert data["hr_override_status"] == "Maybe"
    assert data["hr_notes"] == "Needs technical screening first."
    assert data["reviewed_at"] is not None
    assert data["reviewed_by_id"] is not None

    # Clear override
    res_clear = auth_client.patch(
        f"/api/candidates/{cand.id}/review",
        json={"hr_override_status": None, "hr_notes": "Override cleared."},
    )
    assert res_clear.status_code == 200
    assert res_clear.json()["hr_override_status"] is None
    assert res_clear.json()["recommendation"] == "Shortlist"


def test_hr_review_invalid_status_rejected(client: TestClient, db):
    auth_client = _create_user_and_auth(client, "hr_invalid@test.com")
    job_id = _create_sample_job(auth_client)
    cand = _create_sample_candidate(db, job_id)

    res = auth_client.patch(
        f"/api/candidates/{cand.id}/review",
        json={"hr_override_status": "InvalidStatus"},
    )
    assert res.status_code == 400


def test_hr_review_cross_user_isolation(client: TestClient, db):
    client_a = _create_user_and_auth(TestClient(client.app), "user_a@test.com")
    client_b = _create_user_and_auth(TestClient(client.app), "user_b@test.com")

    job_a = _create_sample_job(client_a)
    cand_a = _create_sample_candidate(db, job_a)

    # User B attempts to review User A's candidate -> 404
    res = client_b.patch(
        f"/api/candidates/{cand_a.id}/review",
        json={"hr_override_status": "Reject"},
    )
    assert res.status_code == 404


# ── Test CSV Export with Sanitization ───────────────────────────────────────

def test_export_csv_with_formula_sanitization(client: TestClient, db):
    auth_client = _create_user_and_auth(client, "csv_user@test.com")
    job_id = _create_sample_job(auth_client, title="Machine Learning Lead")
    
    # Candidate with formula injection attempt
    _create_sample_candidate(
        db,
        job_id,
        filename="injection_cv.pdf",
        name="@DangerousCommand",
        email="=cmd|' /C calc'!A0",
        score=92.0,
        recommendation="Shortlist",
    )
    # Another normal candidate
    _create_sample_candidate(
        db,
        job_id,
        filename="bob_cv.pdf",
        name="Bob Smith",
        email="bob@example.com",
        score=65.0,
        recommendation="Maybe",
    )

    res = auth_client.get(f"/api/jobs/{job_id}/export.csv")
    assert res.status_code == 200
    assert "text/csv" in res.headers["content-type"]
    assert "cv-screening_machine_learning_lead_" in res.headers["content-disposition"]

    content = res.content.decode("utf-8")
    # Must start with UTF-8 BOM
    assert content.startswith("\ufeff")

    # Formula injection must be sanitized with leading single quote
    assert "'@DangerousCommand" in content
    assert "'=cmd|' /C calc'!A0" in content
    assert "Bob Smith" in content


def test_export_csv_filter_respect(client: TestClient, db):
    auth_client = _create_user_and_auth(client, "csv_filter@test.com")
    job_id = _create_sample_job(auth_client)

    _create_sample_candidate(db, job_id, name="Shortlisted Candidate", score=88.0, recommendation="Shortlist")
    _create_sample_candidate(db, job_id, name="Rejected Candidate", score=40.0, recommendation="Reject")

    # Export with filter recommendation=Shortlist
    res = auth_client.get(f"/api/jobs/{job_id}/export.csv?recommendation=Shortlist")
    assert res.status_code == 200
    content = res.content.decode("utf-8")
    assert "Shortlisted Candidate" in content
    assert "Rejected Candidate" not in content


# ── Test ReportLab PDF Export ───────────────────────────────────────────────

def test_export_pdf_valid_and_non_empty(client: TestClient, db):
    auth_client = _create_user_and_auth(client, "pdf_user@test.com")
    job_id = _create_sample_job(auth_client, title="NLP Research Engineer")

    _create_sample_candidate(
        db,
        job_id,
        name="Clara Oswald",
        score=94.0,
        recommendation="Shortlist",
    )

    res = auth_client.get(f"/api/jobs/{job_id}/export.pdf")
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/pdf"
    assert "cv-screening_nlp_research_engineer_" in res.headers["content-disposition"]
    # Check PDF magic bytes
    assert res.content.startswith(b"%PDF-")
    assert len(res.content) > 1000


def test_export_pdf_handles_empty_candidates_gracefully(client: TestClient):
    auth_client = _create_user_and_auth(client, "pdf_empty@test.com")
    job_id = _create_sample_job(auth_client, title="Empty Job")

    res = auth_client.get(f"/api/jobs/{job_id}/export.pdf")
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/pdf"
    assert res.content.startswith(b"%PDF-")


# ── Test Server-side Pagination & Stats ─────────────────────────────────────

def test_candidates_pagination_and_summary_stats(client: TestClient, db):
    auth_client = _create_user_and_auth(client, "pagination@test.com")
    job_id = _create_sample_job(auth_client)

    # Create 3 candidates: 85 (Shortlist), 65 (Maybe), 42 (Reject)
    _create_sample_candidate(db, job_id, filename="c1.pdf", score=85.0, recommendation="Shortlist")
    _create_sample_candidate(db, job_id, filename="c2.pdf", score=65.0, recommendation="Maybe")
    _create_sample_candidate(db, job_id, filename="c3.pdf", score=42.0, recommendation="Reject")

    # Request with paginate=true
    res = auth_client.get(f"/api/jobs/{job_id}/candidates?paginate=true&page=1&page_size=2")
    assert res.status_code == 200
    data = res.json()
    assert "items" in data
    assert "stats" in data
    assert len(data["items"]) == 2  # page_size=2
    assert data["total"] == 3
    assert data["total_pages"] == 2

    # Verify stats
    stats = data["stats"]
    assert stats["total"] == 3
    assert stats["shortlist_count"] == 1
    assert stats["maybe_count"] == 1
    assert stats["reject_count"] == 1
    assert stats["avg_score"] == pytest.approx(64.0, abs=0.5)
    assert len(stats["score_histogram"]) == 10

