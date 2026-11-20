"""Integration tests for Candidates API endpoints."""

import io
from unittest.mock import AsyncMock, patch
import docx
import pytest
from fastapi.testclient import TestClient

from app.tests.conftest import create_authenticated_client

MOCK_AI_OUTPUT = {
    "candidate_name": "Diana Prince",
    "candidate_email": "diana@themyscira.gov",
    "candidate_phone": "+1 800 555 1234",
    "email_present": True,
    "years_of_experience": 6.0,
    "sub_scores": {
        "skills_match": 95.0,
        "experience_relevance": 95.0,
        "education_fit": 90.0,
        "overall_relevance": 95.0,
        "ml_project_quality": 90.0,
    },
    "skills_found": ["Python", "FastAPI", "Docker", "PostgreSQL"],
    "missing_skills": [],
    "experience_summary": "6 years building distributed backend architectures.",
    "education_summary": "M.Sc. from Amazon Academy.",
    "education": [{"degree": "M.Sc.", "institution": "Amazon Academy", "year": "2018"}],
    "experience": [{"title": "Lead Engineer", "company": "Global Justice", "duration": "2018-2024", "highlights": ["Engineered secure systems"]}],
    "match_score": 95.0,
    "key_strengths": ["6 years of high-performance backend architecture", "Direct proficiency in FastAPI and Python", "Strong database optimization skills"],
    "concerns": [],
    "has_ml_work": True,
    "ml_projects": [
        {
            "name": "Threat Classifier",
            "tools": ["PyTorch", "Hugging Face"],
            "what_it_did": "Classifies incoming network anomalies",
            "real_world_impact": "99.4% detection rate",
            "quality_rating": 5,
            "relevance_to_job": "Aligns with AI infrastructure requirements",
        }
    ],
    "suspicious_content": None,
    "reasoning": "Diana possesses deep mastery across backend Python frameworks and demonstrated ML capability.",
    "recommendation": "Shortlist",
    "summary": "Diana is an exemplary lead engineer with deep backend expertise.",
}


def _make_sample_docx(text: str = "Diana Prince. Lead Backend Engineer with 6 years experience in Python, FastAPI, Docker, and PostgreSQL.") -> io.BytesIO:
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
            "title": "Senior Backend Developer",
            "description": "Building high-scale Python APIs with FastAPI and Docker.",
            "required_skills": ["Python", "FastAPI", "Docker", "PostgreSQL"],
            "required_experience_years": 4,
        },
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_upload_and_screen_single_candidate(client: TestClient):
    auth_client = create_authenticated_client(client, "hr@upload.com")
    job_id = _create_job(auth_client)
    docx_file = _make_sample_docx()

    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score:
        mock_score.return_value = (MOCK_AI_OUTPUT, "gemini-3-flash-preview")

        res = auth_client.post(
            f"/api/jobs/{job_id}/candidates/upload",
            files={"files": ("diana_resume.docx", docx_file.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )

        assert res.status_code == 200
        data = res.json()
        assert data["total_files"] == 1
        assert data["processed"] == 1
        assert data["failed"] == 0
        candidate_res = data["candidates"][0]
        assert candidate_res["status"] == "completed"
        assert candidate_res["score"] >= 90
        assert candidate_res["recommendation"] == "Shortlist"
        assert mock_score.call_count == 1


def test_deduplication_cache_hit_and_version_invalidation(client: TestClient):
    auth_client = create_authenticated_client(client, "hr@cache.com")
    job_id = _create_job(auth_client)
    docx_bytes = _make_sample_docx().getvalue()

    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score:
        mock_score.return_value = (MOCK_AI_OUTPUT, "gemini-3-flash-preview")

        # 1. First upload -> processed
        res1 = auth_client.post(
            f"/api/jobs/{job_id}/candidates/upload",
            files={"files": ("diana_resume.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert res1.status_code == 200
        assert res1.json()["candidates"][0]["status"] == "completed"
        assert mock_score.call_count == 1

        # 2. Second upload identical file -> CACHE HIT!
        res2 = auth_client.post(
            f"/api/jobs/{job_id}/candidates/upload",
            files={"files": ("diana_resume.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert res2.status_code == 200
        assert res2.json()["candidates"][0]["status"] == "cached"
        # Verify score_candidate was NOT called again
        assert mock_score.call_count == 1

        # 3. Edit job description/skills -> increments job version to 2
        update_res = auth_client.put(
            f"/api/jobs/{job_id}",
            json={"title": "Senior Backend Developer", "required_experience_years": 5},
        )
        assert update_res.status_code == 200
        assert update_res.json()["version"] == 2

        # 4. Third upload identical file -> Cache is INVALIDATED because job version changed!
        res3 = auth_client.post(
            f"/api/jobs/{job_id}/candidates/upload",
            files={"files": ("diana_resume.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert res3.status_code == 200
        assert res3.json()["candidates"][0]["status"] == "completed"
        # score_candidate called again for new version
        assert mock_score.call_count == 2


def test_list_and_filter_candidates(client: TestClient):
    auth_client = create_authenticated_client(client, "hr@filter.com")
    job_id = _create_job(auth_client)
    docx_bytes = _make_sample_docx().getvalue()

    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score:
        mock_score.return_value = (MOCK_AI_OUTPUT, "gemini-3-flash-preview")
        auth_client.post(
            f"/api/jobs/{job_id}/candidates/upload",
            files={"files": ("diana_resume.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )

    # List candidates
    res = auth_client.get(f"/api/jobs/{job_id}/candidates")
    assert res.status_code == 200
    list_data = res.json()
    assert len(list_data) == 1
    cand = list_data[0]
    assert cand["candidate_name"] == "Diana Prince"
    assert cand["score"] >= 90
    assert cand["recommendation"] == "Shortlist"
    assert cand["has_ml_work"] is True

    # Search filter matching
    res_search = auth_client.get(f"/api/jobs/{job_id}/candidates?q=Diana")
    assert len(res_search.json()) == 1

    # Search filter not matching
    res_search_empty = auth_client.get(f"/api/jobs/{job_id}/candidates?q=NonexistentPerson")
    assert len(res_search_empty.json()) == 0

    # Filter by recommendation
    res_rec = auth_client.get(f"/api/jobs/{job_id}/candidates?recommendation=Shortlist")
    assert len(res_rec.json()) == 1

    res_rec_empty = auth_client.get(f"/api/jobs/{job_id}/candidates?recommendation=Reject")
    assert len(res_rec_empty.json()) == 0


def test_candidate_detail_and_delete(client: TestClient):
    auth_client = create_authenticated_client(client, "hr@detail.com")
    job_id = _create_job(auth_client)
    docx_bytes = _make_sample_docx().getvalue()

    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score:
        mock_score.return_value = (MOCK_AI_OUTPUT, "gemini-3-flash-preview")
        upload_res = auth_client.post(
            f"/api/jobs/{job_id}/candidates/upload",
            files={"files": ("diana_resume.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
    candidate_id = upload_res.json()["candidates"][0]["candidate_id"]

    # 1. Get detail
    detail_res = auth_client.get(f"/api/candidates/{candidate_id}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["id"] == candidate_id
    assert "score_breakdown" in detail["result_json"]

    # 2. Delete candidate
    del_res = auth_client.delete(f"/api/candidates/{candidate_id}")
    assert del_res.status_code == 200
    assert del_res.json()["message"] == "Candidate deleted successfully"

    # 3. Confirm 404
    get_after_del = auth_client.get(f"/api/candidates/{candidate_id}")
    assert get_after_del.status_code == 404


def test_candidate_reanalyze(client: TestClient):
    auth_client = create_authenticated_client(client, "hr@reanalyze.com")
    job_id = _create_job(auth_client)
    docx_bytes = _make_sample_docx().getvalue()

    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score:
        mock_score.return_value = (MOCK_AI_OUTPUT, "gemini-3-flash-preview")
        upload_res = auth_client.post(
            f"/api/jobs/{job_id}/candidates/upload",
            files={"files": ("diana_resume.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
    candidate_id = upload_res.json()["candidates"][0]["candidate_id"]

    # Re-analyze candidate
    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score_again:
        mock_score_again.return_value = (MOCK_AI_OUTPUT, "gemini-3-flash-preview")
        reanalyze_res = auth_client.post(f"/api/candidates/{candidate_id}/reanalyze")
        assert reanalyze_res.status_code == 200
        reanalyze_data = reanalyze_res.json()
        assert reanalyze_data["status"] == "completed"
        assert reanalyze_data["recommendation"] == "Shortlist"
        assert mock_score_again.call_count == 1


def test_cross_user_isolation(client: TestClient):
    # User A creates job and candidate
    client_a = create_authenticated_client(client, "user_a@test.com")
    job_id_a = _create_job(client_a)
    docx_bytes = _make_sample_docx().getvalue()

    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score:
        mock_score.return_value = (MOCK_AI_OUTPUT, "gemini-3-flash-preview")
        up_res = client_a.post(
            f"/api/jobs/{job_id_a}/candidates/upload",
            files={"files": ("diana.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
    candidate_id_a = up_res.json()["candidates"][0]["candidate_id"]

    # User B logs in
    client_b = create_authenticated_client(client, "user_b@test.com")

    # User B cannot upload to User A's job
    res_b_upload = client_b.post(
        f"/api/jobs/{job_id_a}/candidates/upload",
        files={"files": ("hack.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert res_b_upload.status_code == 404

    # User B cannot list candidates of User A's job
    res_b_list = client_b.get(f"/api/jobs/{job_id_a}/candidates")
    assert res_b_list.status_code == 404

    # User B cannot view User A's candidate
    res_b_view = client_b.get(f"/api/candidates/{candidate_id_a}")
    assert res_b_view.status_code == 404

    # User B cannot delete User A's candidate
    res_b_del = client_b.delete(f"/api/candidates/{candidate_id_a}")
    assert res_b_del.status_code == 404


def test_both_models_quota_exhausted_marks_failed_with_clear_message(client: TestClient):
    """When both primary and fallback Gemini models encounter 429 quota exhaustion:
    1. Candidate is marked status='failed'
    2. error_message is set to 'AI daily limit reached, try again later or use Retry'
    3. Server handles gracefully without crashing or hanging
    4. extracted_text is preserved for subsequent retries
    """
    from app.services.gemini_service import GeminiQuotaError

    auth_client = create_authenticated_client(client, "hr@quota.com")
    job_id = _create_job(auth_client)
    docx_bytes = _make_sample_docx("Alice Quota Test Candidate with over six years of verified experience in Python and APIs.").getvalue()

    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score:
        mock_score.side_effect = GeminiQuotaError("AI daily limit reached, try again later or use Retry")

        upload_res = auth_client.post(
            f"/api/jobs/{job_id}/candidates/upload",
            files={"files": ("alice_quota.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )

        assert upload_res.status_code == 200
        data = upload_res.json()
        assert data["total_files"] == 1
        assert data["failed"] == 1
        assert data["processed"] == 0

        failed_cand = data["candidates"][0]
        assert failed_cand["status"] == "failed"
        assert failed_cand["error"] == "AI daily limit reached, try again later or use Retry"
        candidate_id = failed_cand["candidate_id"]

    # Verify candidate record in database via detail endpoint
    detail_res = auth_client.get(f"/api/candidates/{candidate_id}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["status"] == "failed"
    assert detail["error_message"] == "AI daily limit reached, try again later or use Retry"


def test_retry_after_quota_exhaustion_no_duplicate(client: TestClient):
    """Verify that retrying a quota-exhausted candidate:
    1. Re-analyzes the candidate in-place using existing extracted text
    2. Updates status from 'failed' to 'completed'
    3. Retains the exact same candidate_id
    4. Does NOT create duplicate candidate rows
    """
    from app.services.gemini_service import GeminiQuotaError

    auth_client = create_authenticated_client(client, "hr@retry-nodupe.com")
    job_id = _create_job(auth_client)
    docx_bytes = _make_sample_docx("Bob Retry Candidate with five years of production React and TypeScript experience.").getvalue()

    # 1. Initial upload fails due to quota limit
    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score:
        mock_score.side_effect = GeminiQuotaError("AI daily limit reached, try again later or use Retry")
        upload_res = auth_client.post(
            f"/api/jobs/{job_id}/candidates/upload",
            files={"files": ("bob_retry.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert upload_res.status_code == 200
        candidate_id = upload_res.json()["candidates"][0]["candidate_id"]

    # Verify initial candidate count is 1 and status is failed
    list_res1 = auth_client.get(f"/api/jobs/{job_id}/candidates?paginate=true")
    assert list_res1.status_code == 200
    assert list_res1.json()["total"] == 1
    assert list_res1.json()["items"][0]["status"] == "failed"

    # 2. User clicks Retry (calls /candidates/{id}/reanalyze) after quota resets
    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score_retry:
        mock_score_retry.return_value = (MOCK_AI_OUTPUT, "gemini-3.1-flash-lite")
        retry_res = auth_client.post(f"/api/candidates/{candidate_id}/reanalyze")
        assert retry_res.status_code == 200
        retry_data = retry_res.json()
        assert retry_data["id"] == candidate_id
        assert retry_data["status"] == "completed"
        assert retry_data["recommendation"] == "Shortlist"

    # 3. Confirm NO duplicate candidate was created
    list_res2 = auth_client.get(f"/api/jobs/{job_id}/candidates?paginate=true")
    assert list_res2.status_code == 200
    assert list_res2.json()["total"] == 1
    items = list_res2.json()["items"]
    assert len(items) == 1
    assert items[0]["id"] == candidate_id
    assert items[0]["status"] == "completed"


def test_reupload_after_quota_exhaustion_no_duplicate(client: TestClient):
    """Verify that re-uploading the same file after quota exhaustion updates the existing
    record without creating a duplicate candidate row.
    """
    from app.services.gemini_service import GeminiQuotaError

    auth_client = create_authenticated_client(client, "hr@reupload-nodupe.com")
    job_id = _create_job(auth_client)
    docx_bytes = _make_sample_docx("Charlie Reupload Candidate with seven years of systems architecture experience.").getvalue()

    # 1. Initial upload fails due to quota limit
    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score:
        mock_score.side_effect = GeminiQuotaError("AI daily limit reached, try again later or use Retry")
        upload_res = auth_client.post(
            f"/api/jobs/{job_id}/candidates/upload",
            files={"files": ("charlie.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert upload_res.status_code == 200
        orig_candidate_id = upload_res.json()["candidates"][0]["candidate_id"]

    # 2. Re-upload the exact same file once quota is restored
    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score_success:
        mock_score_success.return_value = (MOCK_AI_OUTPUT, "gemini-3.1-flash-lite")
        reupload_res = auth_client.post(
            f"/api/jobs/{job_id}/candidates/upload",
            files={"files": ("charlie.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert reupload_res.status_code == 200
        reupload_data = reupload_res.json()
        assert reupload_data["processed"] == 1
        assert reupload_data["failed"] == 0
        new_cand_res = reupload_data["candidates"][0]
        # Must update the existing candidate ID
        assert new_cand_res["candidate_id"] == orig_candidate_id
        assert new_cand_res["status"] == "completed"

    # 3. Verify total candidates remains exactly 1 (no duplicates)
    list_res = auth_client.get(f"/api/jobs/{job_id}/candidates?paginate=true")
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 1

