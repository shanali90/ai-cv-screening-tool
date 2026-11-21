"""Tests for Dashboard Summary API endpoint and candidate actions consistency."""

import io
from unittest.mock import AsyncMock, patch
import docx
import pytest
from fastapi.testclient import TestClient

from app.tests.conftest import create_authenticated_client
from app.models import Candidate, Job

MOCK_AI_OUTPUT = {
    "candidate_name": "Sarah Connor",
    "candidate_email": "sarah@cyberdyne.org",
    "candidate_phone": "+1 555 0199",
    "email_present": True,
    "years_of_experience": 5.0,
    "sub_scores": {
        "skills_match": 85.0,
        "experience_relevance": 80.0,
        "education_fit": 75.0,
        "overall_relevance": 80.0,
        "ml_project_quality": 70.0,
    },
    "skills_found": ["Python", "FastAPI"],
    "missing_skills": ["Docker"],
    "experience_summary": "5 years building secure software systems.",
    "education_summary": "B.Sc. in Computer Science.",
    "education": [{"degree": "B.Sc.", "institution": "Tech Institute", "year": "2019"}],
    "experience": [{"title": "Software Engineer", "company": "Cyberdyne", "duration": "2019-2024", "highlights": ["Security systems"]}],
    "match_score": 80.0,
    "key_strengths": ["Strong backend security background"],
    "concerns": [],
    "has_ml_work": False,
    "ml_projects": [],
    "suspicious_content": None,
    "reasoning": "Solid engineer.",
    "recommendation": "Shortlist",
    "summary": "Experienced security backend engineer.",
}


def _make_sample_docx(text: str = "Sarah Connor. 5 years Python and FastAPI experience.") -> io.BytesIO:
    doc = docx.Document()
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf


def _create_job(client: TestClient, title: str = "Security Engineer") -> int:
    res = client.post(
        "/api/jobs",
        json={
            "title": title,
            "description": "Building secure Python applications.",
            "required_skills": ["Python", "FastAPI", "Docker"],
            "required_experience_years": 3,
        },
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_dashboard_summary_empty(client: TestClient):
    """A fresh user sees 0 jobs, 0 candidates, 0 attention items, and correct onboarding stats."""
    auth_client = create_authenticated_client(client, "new_user@dashboard.com")

    res = auth_client.get("/api/dashboard/summary")
    assert res.status_code == 200
    data = res.json()

    assert data["total_jobs"] == 0
    assert data["total_candidates"] == 0
    assert data["kpi_stats"]["active_jobs"] == 0
    assert data["kpi_stats"]["screened_cvs"] == 0
    assert data["kpi_stats"]["shortlisted"] == 0
    assert data["kpi_stats"]["pending_review"] == 0
    assert len(data["attention_items"]) == 0
    assert len(data["jobs"]) == 0
    assert len(data["recent_activity"]) == 0
    assert data["onboarding"]["has_jobs"] is False
    assert data["onboarding"]["has_candidates"] is False
    assert data["onboarding"]["has_reviews"] is False


def test_dashboard_summary_with_attention_and_jobs(client: TestClient):
    """User with completed, failed, and maybe_unreviewed candidates gets correct summary."""
    auth_client = create_authenticated_client(client, "hr_summary@dashboard.com")
    job_id = _create_job(auth_client, "DevOps Engineer")

    doc = _make_sample_docx()

    # 1. Upload a completed candidate (Shortlist)
    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score:
        mock_score.return_value = (MOCK_AI_OUTPUT, "gemini-3-flash-preview")
        res1 = auth_client.post(
            f"/api/jobs/{job_id}/candidates/upload",
            files={"files": ("sarah.docx", doc.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert res1.status_code == 200
        cand_id_1 = res1.json()["candidates"][0]["candidate_id"]

    # 2. Upload a failed candidate (empty/corrupted text)
    with patch("app.routers.candidates.extract_text", side_effect=Exception("Unreadable PDF content")):
        res2 = auth_client.post(
            f"/api/jobs/{job_id}/candidates/upload",
            files={"files": ("corrupt.pdf", b"%PDF-invalid", "application/pdf")},
        )
        assert res2.status_code == 200
        cand_id_2 = res2.json()["candidates"][0]["candidate_id"]

    # 3. Query Dashboard summary
    summary_res = auth_client.get("/api/dashboard/summary")
    assert summary_res.status_code == 200
    summary = summary_res.json()

    assert summary["total_jobs"] == 1
    assert summary["total_candidates"] == 2
    assert summary["kpi_stats"]["active_jobs"] == 1
    assert summary["kpi_stats"]["screened_cvs"] == 1
    assert summary["kpi_stats"]["shortlisted"] == 1
    assert summary["kpi_stats"]["pending_review"] == 1
    assert summary["onboarding"]["has_jobs"] is True
    assert summary["onboarding"]["has_candidates"] is True

    # Failed candidate must appear in attention items
    failed_items = [it for it in summary["attention_items"] if it["type"] == "failed"]
    assert len(failed_items) >= 1
    assert failed_items[0]["filename"] == "corrupt.pdf"
    assert "Unreadable PDF" in failed_items[0]["error_message"]

    # Job counts must show 1 shortlist, 0 maybe, 0 reject (and 1 failed not counting as valid verdict)
    job_stats = summary["jobs"][0]
    assert job_stats["title"] == "DevOps Engineer"
    assert job_stats["candidate_count"] == 2
    assert job_stats["verdict_counts"]["shortlist"] == 1

    # Recent activity must contain the screened candidate
    assert len(summary["recent_activity"]) >= 1


def test_dashboard_cross_user_isolation(client: TestClient):
    """User B cannot see User A's jobs, attention items, or recent activity."""
    client_a = create_authenticated_client(client, "user_a@domain.com")
    job_id_a = _create_job(client_a, "Confidential Project Lead")
    doc = _make_sample_docx("Confidential candidate profile with 8 years of software architecture experience.")

    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score:
        mock_score.return_value = (MOCK_AI_OUTPUT, "gemini-3-flash-preview")
        client_a.post(
            f"/api/jobs/{job_id_a}/candidates/upload",
            files={"files": ("secret.docx", doc.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )

    # User A summary
    res_a = client_a.get("/api/dashboard/summary")
    assert res_a.status_code == 200
    assert res_a.json()["total_jobs"] == 1
    assert res_a.json()["total_candidates"] == 1
    assert res_a.json()["kpi_stats"]["active_jobs"] == 1
    assert res_a.json()["kpi_stats"]["screened_cvs"] == 1
    assert res_a.json()["kpi_stats"]["shortlisted"] == 1
    assert res_a.json()["kpi_stats"]["pending_review"] == 0

    # User B logs in
    client_b = create_authenticated_client(client, "user_b@domain.com")
    res_b = client_b.get("/api/dashboard/summary")
    assert res_b.status_code == 200
    assert res_b.json()["total_jobs"] == 0
    assert res_b.json()["total_candidates"] == 0
    assert res_b.json()["kpi_stats"]["active_jobs"] == 0
    assert res_b.json()["kpi_stats"]["screened_cvs"] == 0
    assert res_b.json()["kpi_stats"]["shortlisted"] == 0
    assert res_b.json()["kpi_stats"]["pending_review"] == 0
    assert len(res_b.json()["attention_items"]) == 0
    assert len(res_b.json()["jobs"]) == 0
    assert len(res_b.json()["recent_activity"]) == 0


def test_rescreen_never_duplicates_row(client: TestClient):
    """Re-analyzing an existing candidate updates the candidate in-place without duplicating."""
    auth_client = create_authenticated_client(client, "hr_rescreen@dashboard.com")
    job_id = _create_job(auth_client, "Lead Architect")
    doc = _make_sample_docx()

    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score:
        mock_score.return_value = (MOCK_AI_OUTPUT, "gemini-3-flash-preview")
        upload_res = auth_client.post(
            f"/api/jobs/{job_id}/candidates/upload",
            files={"files": ("architect.docx", doc.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert upload_res.status_code == 200
        cand_id = upload_res.json()["candidates"][0]["candidate_id"]

    # Verify count is 1
    list_res1 = auth_client.get(f"/api/jobs/{job_id}/candidates")
    assert list_res1.status_code == 200
    assert len(list_res1.json()) == 1

    # Trigger re-analyze
    updated_output = dict(MOCK_AI_OUTPUT)
    updated_output["match_score"] = 92.0
    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score:
        mock_score.return_value = (updated_output, "gemini-3-flash-preview")
        rescreen_res = auth_client.post(f"/api/candidates/{cand_id}/reanalyze")
        assert rescreen_res.status_code == 200
        assert rescreen_res.json()["id"] == cand_id

    # Verify count is STILL 1
    list_res2 = auth_client.get(f"/api/jobs/{job_id}/candidates")
    assert list_res2.status_code == 200
    assert len(list_res2.json()) == 1
    assert list_res2.json()[0]["id"] == cand_id


def test_delete_candidate_updates_dashboard_counts_immediately(client: TestClient):
    """Deleting a candidate updates dashboard counts and removes candidate from attention items."""
    auth_client = create_authenticated_client(client, "hr_del_summary@dashboard.com")
    job_id = _create_job(auth_client, "Principal Engineer")
    doc = _make_sample_docx()

    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score:
        mock_score.return_value = (MOCK_AI_OUTPUT, "gemini-3-flash-preview")
        upload_res = auth_client.post(
            f"/api/jobs/{job_id}/candidates/upload",
            files={"files": ("eng1.docx", doc.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert upload_res.status_code == 200
        cand_id = upload_res.json()["candidates"][0]["candidate_id"]

    # Verify summary has 1 candidate
    s1 = auth_client.get("/api/dashboard/summary").json()
    assert s1["total_candidates"] == 1
    assert s1["jobs"][0]["candidate_count"] == 1

    # Delete candidate
    del_res = auth_client.delete(f"/api/candidates/{cand_id}")
    assert del_res.status_code == 200

    # Verify summary updates immediately to 0 candidates without server-side caching
    s2 = auth_client.get("/api/dashboard/summary").json()
    assert s2["total_candidates"] == 0
    assert s2["jobs"][0]["candidate_count"] == 0
    assert s2["kpi_stats"]["screened_cvs"] == 0
    assert s2["kpi_stats"]["shortlisted"] == 0


def test_dashboard_kpi_counts_with_maybe_unreviewed(client: TestClient):
    """Unreviewed Maybe candidates count toward pending_review; HR review updates KPI counts."""
    auth_client = create_authenticated_client(client, "hr_kpi_maybe@dashboard.com")
    job_id = _create_job(auth_client, "QA Automation Engineer")
    doc = _make_sample_docx("Sample candidate profile with extensive software quality assurance experience.")

    maybe_output = dict(MOCK_AI_OUTPUT)
    maybe_output["recommendation"] = "Maybe"
    maybe_output["sub_scores"] = {
        "skills_match": 60.0,
        "experience_relevance": 55.0,
        "education_fit": 50.0,
        "overall_relevance": 60.0,
        "ml_project_quality": 50.0,
    }
    maybe_output["match_score"] = 58.0

    with patch("app.routers.candidates.score_candidate", new_callable=AsyncMock) as mock_score:
        mock_score.return_value = (maybe_output, "gemini-3-flash-preview")
        upload_res = auth_client.post(
            f"/api/jobs/{job_id}/candidates/upload",
            files={"files": ("maybe_cand.docx", doc.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert upload_res.status_code == 200
        cand_id = upload_res.json()["candidates"][0]["candidate_id"]

    # Before review: pending_review must be 1, shortlisted must be 0
    s1 = auth_client.get("/api/dashboard/summary").json()
    assert s1["kpi_stats"]["active_jobs"] == 1
    assert s1["kpi_stats"]["screened_cvs"] == 1
    assert s1["kpi_stats"]["shortlisted"] == 0
    assert s1["kpi_stats"]["pending_review"] == 1

    # HR reviews candidate with override to Shortlist
    rev_res = auth_client.patch(
        f"/api/candidates/{cand_id}/review",
        json={"hr_override_status": "Shortlist", "hr_notes": "Strong culture fit confirmed"},
    )
    assert rev_res.status_code == 200

    # After review: pending_review must be 0, shortlisted must be 1
    s2 = auth_client.get("/api/dashboard/summary").json()
    assert s2["kpi_stats"]["active_jobs"] == 1
    assert s2["kpi_stats"]["screened_cvs"] == 1
    assert s2["kpi_stats"]["shortlisted"] == 1
    assert s2["kpi_stats"]["pending_review"] == 0
    assert s2["onboarding"]["has_reviews"] is True

