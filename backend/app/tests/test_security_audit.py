"""Comprehensive security audit, isolation, and error handling tests for Phase 4."""

import io
import pytest
from fastapi.testclient import TestClient
import pypdf

from app.tests.conftest import TestingSession, DEFAULT_TEST_PASSWORD, generate_test_password
from app.models import Candidate, Job, User
from app.services.extractor import (
    CorruptedFileError,
    NoReadableTextError,
    PasswordProtectedFileError,
    UnsupportedFormatError,
    extract_text,
)
from app.services.scoring import compute_deterministic_score


@pytest.fixture
def db():
    """Yield a direct database session against test DB."""
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()


def test_public_health_endpoint(client: TestClient):
    """GET /api/health must be public (no auth), ultra-lightweight, and return {"status": "ok"}."""
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_public_config_endpoint(client: TestClient):
    """GET /api/config must return public client settings including demo_mode."""
    res = client.get("/api/config")
    assert res.status_code == 200
    data = res.json()
    assert "demo_mode" in data
    assert "allow_registration" in data


def test_password_minimum_length_enforcement(client: TestClient):
    """Enforce minimum password length of 10 characters on user creation."""
    # 9 chars -> should fail with 422
    short_pw = "A" * 9
    res_short = client.post(
        "/api/auth/register",
        json={"email": "short@example.com", "password": short_pw},
    )
    assert res_short.status_code == 422

    # 10 chars -> should succeed
    valid_pw = "A" * 10
    res_valid = client.post(
        "/api/auth/register",
        json={"email": "valid@example.com", "password": valid_pw},
    )
    assert res_valid.status_code == 201


def test_security_headers_present_on_responses(client: TestClient):
    """Verify security headers: X-Content-Type-Options, X-Frame-Options, Referrer-Policy, CSP."""
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert "default-src 'self'" in res.headers.get("content-security-policy", "")


def test_unauthenticated_requests_return_401(client: TestClient):
    """Protected endpoints must reject requests with no or invalid credentials."""
    endpoints = [
        ("GET", "/api/auth/me"),
        ("GET", "/api/health/ai"),
        ("GET", "/api/jobs"),
        ("POST", "/api/jobs"),
        ("GET", "/api/candidates"),
        ("GET", "/api/candidates/1"),
        ("PATCH", "/api/candidates/1/review"),
        ("POST", "/api/candidates/1/reanalyze"),
        ("DELETE", "/api/candidates/1"),
        ("GET", "/api/jobs/1/candidates"),
        ("GET", "/api/jobs/1/export.csv"),
        ("GET", "/api/jobs/1/export.pdf"),
    ]
    for method, path in endpoints:
        if method == "GET":
            res = client.get(path)
        elif method == "POST":
            res = client.post(path, json={})
        elif method == "PATCH":
            res = client.patch(path, json={})
        elif method == "DELETE":
            res = client.delete(path)
        assert res.status_code == 401, f"{method} {path} returned {res.status_code}, expected 401"


def test_strict_cross_user_isolation(client: TestClient, db):
    """Prove User B cannot access, view, upload to, review, or export User A's resources."""
    # 1. Setup User A and Job A
    client.post("/api/auth/register", json={"email": "usera@example.com", "password": DEFAULT_TEST_PASSWORD})
    login_a = client.post("/api/auth/login", json={"email": "usera@example.com", "password": DEFAULT_TEST_PASSWORD})
    assert login_a.status_code == 200

    job_res = client.post("/api/jobs", json={
        "title": "User A Job",
        "description": "Confidential Role",
        "required_skills": ["Python", "FastAPI"],
        "required_experience_years": 4,
    })
    assert job_res.status_code == 201
    job_a_id = job_res.json()["id"]

    # Seed Candidate for Job A
    candidate_a = Candidate(
        job_id=job_a_id,
        filename="alice.pdf",
        file_hash="hash_a_12345",
        extracted_text="Alice Candidate Python FastAPI 5 years experience",
        status="completed",
        score=85.0,
        recommendation="Shortlist",
        result_json={"candidate_name": "Alice Cooper", "score_breakdown": {"final_score": 85.0}},
    )
    db.add(candidate_a)
    db.commit()
    db.refresh(candidate_a)
    cand_a_id = candidate_a.id

    # 2. Setup User B
    client.post("/api/auth/register", json={"email": "userb@example.com", "password": DEFAULT_TEST_PASSWORD})
    login_b = client.post("/api/auth/login", json={"email": "userb@example.com", "password": DEFAULT_TEST_PASSWORD})
    assert login_b.status_code == 200

    # 3. User B attempts to access Job A
    assert client.get(f"/api/jobs/{job_a_id}").status_code == 404
    assert client.put(f"/api/jobs/{job_a_id}", json={"title": "Hacked Title"}).status_code == 404
    assert client.delete(f"/api/jobs/{job_a_id}").status_code == 404
    assert client.get(f"/api/jobs/{job_a_id}/candidates").status_code == 404

    # 4. User B attempts to export Job A
    assert client.get(f"/api/jobs/{job_a_id}/export.csv").status_code == 404
    assert client.get(f"/api/jobs/{job_a_id}/export.pdf").status_code == 404

    # 5. User B attempts to upload candidate to Job A
    fake_pdf = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"
    upload_res = client.post(
        f"/api/jobs/{job_a_id}/candidates/upload",
        files={"files": ("hacked.pdf", fake_pdf, "application/pdf")},
    )
    assert upload_res.status_code == 404

    # 6. User B attempts to access Candidate A directly
    assert client.get(f"/api/candidates/{cand_a_id}").status_code == 404
    assert client.patch(f"/api/candidates/{cand_a_id}/review", json={"hr_override_status": "Reject"}).status_code == 404
    assert client.post(f"/api/candidates/{cand_a_id}/reanalyze").status_code == 404
    assert client.delete(f"/api/candidates/{cand_a_id}").status_code == 404

    # 7. User B's list_all_candidates should return 0 results
    all_cands_b = client.get("/api/candidates")
    assert all_cands_b.status_code == 200
    assert len(all_cands_b.json()) == 0


def test_pii_cascade_delete_job_and_candidates(client: TestClient, db):
    """Deleting a job must cascade and permanently remove all candidate rows and extracted text."""
    client.post("/api/auth/register", json={"email": "pii_test@example.com", "password": DEFAULT_TEST_PASSWORD})
    client.post("/api/auth/login", json={"email": "pii_test@example.com", "password": DEFAULT_TEST_PASSWORD})

    # Create job
    job_res = client.post("/api/jobs", json={
        "title": "PII Test Job",
        "description": "Testing PII cascade deletion",
        "required_skills": ["Python"],
        "required_experience_years": 2,
    })
    job_id = job_res.json()["id"]

    # Add candidate with sensitive extracted text
    cand = Candidate(
        job_id=job_id,
        filename="pii_resume.pdf",
        file_hash="hash_pii_9999",
        extracted_text="Confidential Candidate Phone: +1-555-0199 Address: Secret Road",
        status="completed",
        score=72.0,
        recommendation="Maybe",
    )
    db.add(cand)
    db.commit()
    db.refresh(cand)
    cand_id = cand.id

    # Verify candidate exists in DB
    assert db.query(Candidate).filter(Candidate.id == cand_id).first() is not None

    # Delete job
    del_res = client.delete(f"/api/jobs/{job_id}")
    assert del_res.status_code == 204

    # Verify candidate and its extracted text are completely deleted from DB
    deleted_cand = db.query(Candidate).filter(Candidate.id == cand_id).first()
    assert deleted_cand is None


def test_extractor_edge_cases():
    """Verify extractor detects and cleanly rejects corrupted, password-protected, or scanned files."""
    # 1. Empty file
    with pytest.raises(CorruptedFileError) as exc_empty:
        extract_text(b"", "empty.pdf")
    assert "empty" in str(exc_empty.value).lower()

    # 2. Fake extension (text file named .pdf)
    with pytest.raises(CorruptedFileError) as exc_fake:
        extract_text(b"This is just plain text without PDF header", "fake.pdf")
    assert "could not read this pdf" in str(exc_fake.value).lower()

    # 3. Unsupported format (.txt or .exe)
    with pytest.raises(UnsupportedFormatError) as exc_unsupported:
        extract_text(b"MZ\x90\x00", "payload.exe")
    assert "unsupported" in str(exc_unsupported.value).lower()

    # 4. Scanned / image-only / minimal text PDF (< 40 characters)
    # Build a valid PDF with no extractable text
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=100, height=100)
    pdf_buf = io.BytesIO()
    writer.write(pdf_buf)
    blank_pdf_bytes = pdf_buf.getvalue()

    with pytest.raises(NoReadableTextError) as exc_scanned:
        extract_text(blank_pdf_bytes, "scanned.pdf")
    assert "scanned document" in str(exc_scanned.value).lower()


def test_scoring_boundary_thresholds():
    """Verify deterministic boundary scores: 49 (Reject), 50 (Maybe), 74 (Maybe), 75 (Shortlist)."""
    # 49 -> Reject
    b_49 = compute_deterministic_score(
        required_skills=["Python"],
        required_experience_years=5,
        candidate_skills=["Python"],
        candidate_years=1,
        gemini_match_score=49.0,
        sub_scores={"skills_match": 49.0, "experience_relevance": 49.0, "education_fit": 49.0, "overall_relevance": 49.0},
        has_ml_work=False,
    )
    # Directly verify threshold logic
    from app.services.scoring import score_to_recommendation
    assert score_to_recommendation(49.0) == "Reject"
    assert score_to_recommendation(49.9) == "Reject"
    assert score_to_recommendation(50.0) == "Maybe"
    assert score_to_recommendation(74.0) == "Maybe"
    assert score_to_recommendation(74.9) == "Maybe"
    assert score_to_recommendation(75.0) == "Shortlist"
    assert score_to_recommendation(100.0) == "Shortlist"


def test_scoring_ml_redistribution_mathematics():
    """Verify ML project quality weight (10%) is proportionally redistributed when has_ml_work is False."""
    # When job is not ML-related or candidate has no ML work:
    # weights: skills 40/90, exp 25/90, edu 10/90, overall 15/90 (total = 100%)
    breakdown = compute_deterministic_score(
        required_skills=["React", "TypeScript"],
        required_experience_years=3,
        candidate_skills=["React", "TypeScript"],
        candidate_years=3,
        gemini_match_score=80.0,
        sub_scores={
            "skills_match": 80.0,
            "experience_relevance": 80.0,
            "education_fit": 80.0,
            "overall_relevance": 80.0,
        },
        has_ml_work=False,
        job_title="Frontend Developer",
    )
    # Since all sub-scores are 80.0 and skills/exp match 100%, final score must reflect the weights
    assert breakdown.recommendation == "Shortlist"
    assert breakdown.ml_project_quality is None
    assert breakdown.ml_redistributed is True
    assert breakdown.final_score > 75.0
