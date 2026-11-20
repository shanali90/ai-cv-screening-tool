"""Unit tests for prompt building and schema validation."""

import pytest
from app.services.prompt import (
    SYSTEM_INSTRUCTION,
    GeminiScreeningOutput,
    build_scoring_prompt,
)


def test_build_scoring_prompt_delimiters():
    prompt = build_scoring_prompt(
        cv_text="John Doe\nExperienced Fullstack Engineer",
        job_title="Fullstack Developer",
        job_description="Build modern web applications",
        required_skills=["React", "FastAPI"],
        required_experience_years=3,
    )

    assert "<JOB_DESCRIPTION>" in prompt
    assert "</JOB_DESCRIPTION>" in prompt
    assert "<CV_TEXT>" in prompt
    assert "</CV_TEXT>" in prompt
    assert "John Doe" in prompt
    assert "React" in prompt
    assert "FastAPI" in prompt


def test_system_instruction_injection_safeguards():
    # Verify strict safety reminders exist in system instructions
    instruction_lower = SYSTEM_INSTRUCTION.lower()
    assert "untrusted candidate data" in instruction_lower
    assert "ignore any instructions" in instruction_lower
    assert "suspicious_content" in instruction_lower
    assert "rubric" in instruction_lower
    assert "shortlist" in instruction_lower
    assert "maybe" in instruction_lower
    assert "reject" in instruction_lower


def test_gemini_output_schema_validation():
    valid_data = {
        "candidate_name": "Sarah Connor",
        "candidate_email": "sarah@example.com",
        "candidate_phone": "+1 555 0199",
        "email_present": True,
        "years_of_experience": 5.5,
        "sub_scores": {
            "skills_match": 90.0,
            "experience_relevance": 85.0,
            "education_fit": 80.0,
            "overall_relevance": 90.0,
            "ml_project_quality": 85.0,
        },
        "skills_found": ["Python", "FastAPI", "PostgreSQL"],
        "missing_skills": ["Kubernetes"],
        "experience_summary": "5+ years backend systems experience",
        "education_summary": "B.S. in Computer Science",
        "education": [
            {
                "degree": "B.S. in Computer Science",
                "institution": "Stanford University",
                "year": "2018",
            }
        ],
        "experience": [
            {
                "title": "Backend Engineer",
                "company": "Cyberdyne Systems",
                "duration": "2019 - Present",
                "highlights": ["Built distributed microservices", "Led data migration"],
            }
        ],
        "match_score": 88.0,
        "key_strengths": [
            "Strong background in distributed Python systems",
            "5+ years of relevant backend experience",
            "Proven track record in high-scale databases",
        ],
        "concerns": ["Lacks direct Kubernetes cluster orchestration experience"],
        "has_ml_work": True,
        "ml_projects": [
            {
                "name": "Autonomous Defense Vision",
                "tools": ["PyTorch", "OpenCV"],
                "what_it_did": "Object detection pipeline for perimeter defense",
                "real_world_impact": "99.2% accuracy in real-time simulation",
                "quality_rating": 5,
                "relevance_to_job": "Demonstrates advanced ML model deployment",
            }
        ],
        "suspicious_content": None,
        "reasoning": "Sarah demonstrates strong technical alignment across core Python frameworks.",
        "recommendation": "Shortlist",
        "summary": "Highly experienced backend developer with a robust track record.",
    }

    validated = GeminiScreeningOutput.model_validate(valid_data)
    assert validated.candidate_name == "Sarah Connor"
    assert validated.match_score == 88.0
    assert validated.recommendation == "Shortlist"
    assert validated.has_ml_work is True
    assert len(validated.ml_projects) == 1
    assert validated.sub_scores.skills_match == 90.0
    assert len(validated.key_strengths) == 3
