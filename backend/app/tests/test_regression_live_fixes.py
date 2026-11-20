"""Regression tests for live bug fixes:
1. NUL byte and icon-font sanitization during extraction and persistence.
2. Isolated candidate save failure during multi-file upload (no 500 error, other files succeed).
3. AI Health check 10-minute caching and 60-second rate-limiting.
4. HEAD /api/health answers with 200 and empty body.
5. Global unhandled exception handler returns ref id and logs cleanly.
"""

import io
import time
from unittest.mock import AsyncMock, patch, MagicMock
import docx
import pytest
from fastapi.testclient import TestClient

from app.tests.conftest import create_authenticated_client
from app.services.gemini_service import reset_ai_health_cache, GeminiQuotaError
from app.services.sanitizer import sanitize_text, sanitize_data
from app.database import get_db
from app.models import Candidate

MOCK_AI_RESPONSE = {
    "candidate_name": "Diana\x00 Prince\uf095",
    "candidate_email": "diana\x00@example.com",
    "candidate_phone": "\x00123\x00 456 7899 \uf095",
    "email_present": True,
    "years_of_experience": 5.0,
    "sub_scores": {
        "skills_match": 90.0,
        "experience_relevance": 85.0,
        "education_fit": 80.0,
        "overall_relevance": 88.0,
        "ml_project_quality": 80.0,
    },
    "skills_found": ["Python\x00", "FastAPI\uf0e0", "Docker"],
    "missing_skills": [],
    "experience_summary": "5 years \x00of experience with \uf09a microservices.",
    "education_summary": "B.Sc. in Computer \x00Science.",
    "education": [{"degree": "B.Sc.", "institution": "Tech\x00 University", "year": "2019"}],
    "experience": [{"title": "Software\x00 Engineer", "company": "Acme\uf095 Corp", "duration": "2019-2024", "highlights": ["Built\x00 APIs"]}],
    "match_score": 88.0,
    "key_strengths": ["Strong\x00 Python foundation", "Clean API design"],
    "concerns": [],
    "has_ml_work": False,
    "ml_projects": [],
    "suspicious_content": None,
    "reasoning": "Solid candidate\x00 with strong background.",
    "recommendation": "Shortlist",
    "summary": "Experienced engineer\x00 with strong skills \uf095.",
}


def _make_sample_docx(text: str = "Candidate resume text for testing.") -> io.BytesIO:
    doc = docx.Document()
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf


def _create_job(client: TestClient) -> int:
    res = client.post(
        "/api/jobs",
        json={
            "title": "Backend Python Developer",
            "description": "Building backend APIs using Python and FastAPI.",
            "required_skills": ["Python", "FastAPI", "Docker"],
            "required_experience_years": 3,
        },
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_head_health_check(client: TestClient):
    """HEAD /api/health must answer 200 with an empty body."""
    response = client.head("/api/health")
    assert response.status_code == 200
    assert response.text == "" or response.text is None or len(response.content) == 0


def test_nul_and_icon_font_sanitization_in_upload(client: TestClient):
    """Upload CV where extracted text and AI response contain \\x00 and icon-font characters.
    Verify they are stripped from extracted_text, filename, and result_json.
    """
    auth_client = create_authenticated_client(client, "hr_sanitizer@example.com")
    job_id = _create_job(auth_client)

    docx_file = _make_sample_docx("Valid text in docx")

    raw_extracted = (
        "Diana Prince \uf095 \x00123\x00 456 7899 \uf0e0 diana@example.com\n"
        "Senior Backend Developer with 5 years experience in Python\x00, FastAPI, Docker.\n"
        "\uf09a Social handle: diana_dev\n"
    )

    with patch("app.routers.candidates.extract_text", return_value=(raw_extracted, False)), \
         patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score:
        mock_score.return_value = (MOCK_AI_RESPONSE, "gemini-3-flash-preview")

        res = auth_client.post(
            f"/api/jobs/{job_id}/candidates/upload",
            files={"files": ("diana_\x00resume.docx", docx_file.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )

        assert res.status_code == 200
        data = res.json()
        assert data["total_files"] == 1
        assert data["processed"] == 1
        assert data["failed"] == 0

        candidate_id = data["candidates"][0]["candidate_id"]

        # Fetch candidate detail from API
        detail_res = auth_client.get(f"/api/candidates/{candidate_id}")
        assert detail_res.status_code == 200
        detail = detail_res.json()

        # Assert no NUL bytes anywhere in returned fields
        assert "\x00" not in detail["filename"]
        assert "\uf095" not in detail["filename"]
        assert "\x00" not in detail["extracted_text"]
        assert "\uf095" not in detail["extracted_text"]

        res_json = detail["result_json"]
        assert "\x00" not in res_json["candidate_name"]
        assert "\x00" not in res_json["candidate_email"]
        assert "\uf095" not in res_json["candidate_name"]

        # Check raw database model
        from app.database import SessionLocal
        db = SessionLocal()
        try:
            cand = db.query(Candidate).filter(Candidate.id == candidate_id).first()
            assert cand is not None
            assert "\x00" not in cand.extracted_text
            assert "\uf095" not in cand.extracted_text
            assert "\x00" not in cand.filename
            
            # Check result_json recursively
            res_str = str(cand.result_json)
            assert "\x00" not in res_str
            assert "\uf095" not in res_str
            assert "\uf0e0" not in res_str
        finally:
            db.close()


def test_isolated_save_failure_in_multi_file_upload(client: TestClient):
    """If saving candidate 1 fails due to a DB error, candidate 2 should still succeed.
    The endpoint must return 200 with one failed and one completed candidate.
    """
    auth_client = create_authenticated_client(client, "hr_multi@example.com")
    job_id = _create_job(auth_client)

    doc1 = _make_sample_docx("Alice Engineer. 5 years Python and FastAPI experience.")
    doc2 = _make_sample_docx("Bob Developer. 4 years Python and Docker experience.")

    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score:
        mock_score.return_value = (MOCK_AI_RESPONSE, "gemini-3-flash-preview")

        commit_calls = 0
        from sqlalchemy.orm import Session
        original_commit = Session.commit

        def conditional_commit(self):
            nonlocal commit_calls
            commit_calls += 1
            if commit_calls == 1:
                raise RuntimeError("Simulated transient PostgreSQL disk/lock failure")
            return original_commit(self)

        with patch.object(Session, "commit", conditional_commit):
            res = auth_client.post(
                f"/api/jobs/{job_id}/candidates/upload",
                files=[
                    ("files", ("alice.docx", doc1.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
                    ("files", ("bob.docx", doc2.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
                ],
            )

        assert res.status_code == 200
        data = res.json()
        assert data["total_files"] == 2
        assert data["processed"] == 1
        assert data["failed"] == 1

        cand_results = data["candidates"]
        assert len(cand_results) == 2

        failed_cand = next(c for c in cand_results if c["filename"] == "alice.docx")
        assert failed_cand["status"] == "failed"
        assert "Simulated transient PostgreSQL" in failed_cand["error"]

        success_cand = next(c for c in cand_results if c["filename"] == "bob.docx")
        assert success_cand["status"] == "completed"


def test_ai_health_caching_and_rate_limiting(client: TestClient):
    """Test 10-minute caching and 60-second probe rate-limiting."""
    auth_client = create_authenticated_client(client, "hr_ai_health@example.com")
    reset_ai_health_cache()

    # 1. Unprobed call on page load -> returns cached/ready without probing Gemini
    with patch("app.services.gemini_service.test_gemini_connection", new_callable=AsyncMock) as mock_probe:
        res = auth_client.get("/api/health/ai")
        assert res.status_code == 200
        data = res.json()
        assert data["cached"] is True
        assert mock_probe.call_count == 0

    # 2. Manual probe trigger -> calls Gemini
    with patch("app.services.gemini_service.test_gemini_connection", new_callable=AsyncMock) as mock_probe:
        mock_probe.return_value = {
            "status": "connected",
            "model": "gemini-3-flash-preview",
            "fallback_model": "gemini-3.1-flash-lite",
            "active_model": "gemini-3-flash-preview",
            "latency_ms": 120.0,
        }
        res2 = auth_client.get("/api/health/ai?probe=true")
        assert res2.status_code == 200
        data2 = res2.json()
        assert data2["status"] == "connected"
        assert data2["cached"] is False
        assert mock_probe.call_count == 1

    # 3. Subsequent normal check within 10 minutes -> returns cached result
    with patch("app.services.gemini_service.test_gemini_connection", new_callable=AsyncMock) as mock_probe:
        res3 = auth_client.get("/api/health/ai")
        assert res3.status_code == 200
        data3 = res3.json()
        assert data3["status"] == "connected"
        assert data3["cached"] is True
        assert mock_probe.call_count == 0

    # 4. Rapid repeated manual probe within 60 seconds -> rate-limited, returns cached
    with patch("app.services.gemini_service.test_gemini_connection", new_callable=AsyncMock) as mock_probe:
        res4 = auth_client.get("/api/health/ai?probe=true")
        assert res4.status_code == 200
        data4 = res4.json()
        assert data4["rate_limited"] is True
        assert data4["cached"] is True
        assert mock_probe.call_count == 0


def test_ai_health_quota_fallback_status(client: TestClient):
    """Test that a 429 quota error sets status='quota_fallback' and message."""
    auth_client = create_authenticated_client(client, "hr_quota@example.com")
    reset_ai_health_cache()

    with patch("app.services.gemini_service.test_gemini_connection", new_callable=AsyncMock) as mock_probe:
        mock_probe.side_effect = GeminiQuotaError("Resource exhausted: 429 quota exceeded")

        res = auth_client.get("/api/health/ai?probe=true")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "quota_fallback"
        assert "quota reached" in data["message"].lower()
