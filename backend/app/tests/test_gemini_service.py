"""Mock-based unit tests for Gemini screening service."""

import json
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from google.genai.errors import APIError
from app.config import get_settings
from app.services.gemini_service import (
    GeminiAuthError,
    GeminiQuotaError,
    GeminiSchemaError,
    score_candidate,
    test_gemini_connection as probe_gemini_connection,
)

SAMPLE_VALID_RESPONSE = json.dumps({
    "candidate_name": "Marcus Wright",
    "candidate_email": "marcus@tech.com",
    "candidate_phone": "+1 234 567 890",
    "email_present": True,
    "years_of_experience": 4.0,
    "sub_scores": {
        "skills_match": 85.0,
        "experience_relevance": 80.0,
        "education_fit": 75.0,
        "overall_relevance": 85.0,
        "ml_project_quality": 80.0,
    },
    "skills_found": ["React", "TypeScript", "Node.js"],
    "missing_skills": ["AWS"],
    "experience_summary": "4 years developing fullstack web applications",
    "education_summary": "B.Sc. in Computer Science",
    "education": [{"degree": "B.Sc.", "institution": "Tech University", "year": "2020"}],
    "experience": [{"title": "Software Developer", "company": "DevCorp", "duration": "2020-2024", "highlights": ["Fullstack dev"]}],
    "match_score": 85.0,
    "key_strengths": ["Solid JavaScript/TypeScript fullstack background", "4 years commercial experience", "Strong portfolio"],
    "concerns": ["No direct AWS cloud deployments listed"],
    "has_ml_work": True,
    "ml_projects": [
        {
            "name": "Smart UI Classifier",
            "tools": ["TensorFlow.js", "Python"],
            "what_it_did": "Automated UI component clustering",
            "real_world_impact": "Accelerated design workflow by 25%",
            "quality_rating": 4,
            "relevance_to_job": "Demonstrates practical AI integration",
        }
    ],
    "suspicious_content": None,
    "reasoning": "Marcus exhibits strong practical front-end engineering with verified full-stack skills.",
    "recommendation": "Shortlist",
    "summary": "Marcus is a capable full-stack developer with strong front-end focus.",
})


@pytest.mark.asyncio
async def test_score_candidate_clean_success():
    with patch("app.services.gemini_service._get_client") as mock_get_client:
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.text = SAMPLE_VALID_RESPONSE
        mock_client.models.generate_content.return_value = mock_response
        mock_get_client.return_value = mock_client

        result, model_used = await score_candidate(
            cv_text="Marcus Wright resume text",
            job_title="Frontend Engineer",
            job_description="React and TypeScript role",
            required_skills=["React", "TypeScript", "AWS"],
            required_experience_years=3,
        )

        settings = get_settings()
        assert result["candidate_name"] == "Marcus Wright"
        assert result["match_score"] == 85.0
        assert model_used == settings.GEMINI_MODEL
        assert result["model_used"] == settings.GEMINI_MODEL


@pytest.mark.asyncio
async def test_score_candidate_retry_on_429():
    with patch("app.services.gemini_service._get_client") as mock_get_client:
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        # First call raises 429 APIError, second call returns valid JSON
        err = APIError(429, {"message": "Rate limit exceeded"})
        mock_success = MagicMock()
        mock_success.text = SAMPLE_VALID_RESPONSE

        mock_client.models.generate_content.side_effect = [err, mock_success]

        with patch("asyncio.sleep", new_callable=AsyncMock):
            result, model_used = await score_candidate(
                cv_text="Marcus Wright resume text",
                job_title="Frontend Engineer",
                job_description="React role",
                required_skills=["React"],
                required_experience_years=2,
            )

        assert result["candidate_name"] == "Marcus Wright"
        assert mock_client.models.generate_content.call_count == 2


@pytest.mark.asyncio
async def test_score_candidate_fallback_model():
    with patch("app.services.gemini_service._get_client") as mock_get_client:
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        # Primary model raises 404 (model not found)
        err_404 = APIError(404, {"message": "Model not found"})

        mock_fb_success = MagicMock()
        mock_fb_success.text = SAMPLE_VALID_RESPONSE

        # First call fails on primary, second succeeds on fallback
        mock_client.models.generate_content.side_effect = [err_404, mock_fb_success]

        result, model_used = await score_candidate(
            cv_text="Marcus Wright resume text",
            job_title="Frontend Engineer",
            job_description="React role",
            required_skills=["React"],
            required_experience_years=2,
        )

        settings = get_settings()
        assert model_used == settings.GEMINI_FALLBACK_MODEL
        assert result["model_used"] == settings.GEMINI_FALLBACK_MODEL


@pytest.mark.asyncio
async def test_score_candidate_repair_retry_on_malformed_json():
    with patch("app.services.gemini_service._get_client") as mock_get_client:
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        # First call returns invalid JSON, second call returns valid JSON
        bad_response = MagicMock()
        bad_response.text = '{"candidate_name": "Incomplete json...'

        good_response = MagicMock()
        good_response.text = SAMPLE_VALID_RESPONSE

        mock_client.models.generate_content.side_effect = [bad_response, good_response]

        result, model_used = await score_candidate(
            cv_text="CV text",
            job_title="Role",
            job_description="Desc",
            required_skills=["Skill"],
            required_experience_years=1,
        )

        assert result["candidate_name"] == "Marcus Wright"
        assert result.get("repaired") is True


@pytest.mark.asyncio
async def test_score_candidate_both_models_quota_exhausted():
    """Verify that when both primary and fallback models raise 429 quota exhaustion,
    score_candidate raises GeminiQuotaError with clear human instruction.
    """
    from app.services.gemini_service import GeminiQuotaError

    with patch("app.services.gemini_service._get_client") as mock_get_client:
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        err_429 = APIError(429, {"message": "Resource has been exhausted (e.g. check quota)."})
        mock_client.models.generate_content.side_effect = err_429

        with patch("asyncio.sleep", new_callable=AsyncMock):
            with pytest.raises(GeminiQuotaError) as exc_info:
                await score_candidate(
                    cv_text="Marcus Wright resume text",
                    job_title="Frontend Engineer",
                    job_description="React role",
                    required_skills=["React"],
                    required_experience_years=2,
                )

        assert "AI daily limit reached, try again later or use Retry" in str(exc_info.value)


@pytest.mark.asyncio
async def test_test_gemini_connection_success():
    with patch("app.services.gemini_service._get_client") as mock_get_client:
        mock_client = MagicMock()
        mock_resp = MagicMock()
        mock_resp.text = '{"ok": true}'
        mock_client.models.generate_content.return_value = mock_resp
        mock_get_client.return_value = mock_client

        settings = get_settings()
        health = await probe_gemini_connection()
        assert health["status"] == "connected"
        assert health["model"] == settings.GEMINI_MODEL
        assert health["response"] == '{"ok": true}'
        assert "latency_ms" in health
