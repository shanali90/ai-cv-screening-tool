"""Unit tests for deterministic multi-factor scoring service."""

import pytest
from app.services.scoring import (
    compute_deterministic_score,
    is_job_ml_related,
    match_skills,
    normalize_skill_token,
)


def test_normalize_skill_token():
    assert normalize_skill_token("ReactJS") == normalize_skill_token("react")
    assert normalize_skill_token("react.js") == normalize_skill_token("React")
    assert normalize_skill_token("Node.JS") == normalize_skill_token("node")
    assert normalize_skill_token("TypeScript") == normalize_skill_token("ts")
    assert normalize_skill_token("PostgreSQL") == normalize_skill_token("postgres")
    assert normalize_skill_token("Kubernetes") == normalize_skill_token("k8s")


def test_match_skills_synonyms():
    required = ["React", "Node.js", "Docker", "AWS", "Python"]
    candidate = ["reactjs", "nodejs", "containers", "Amazon Web Services", "FastAPI"]

    matched, missing = match_skills(required, candidate)
    assert "React" in matched
    assert "Node.js" in matched
    assert "Docker" in matched  # via containers synonym
    assert "AWS" in matched  # via amazon web services synonym
    assert "Python" in missing


def test_is_job_ml_related():
    assert is_job_ml_related("AI Engineer", "Deep learning models", ["PyTorch"]) is True
    assert is_job_ml_related("Full Stack Developer", "Building React apps", ["React", "PostgreSQL"]) is False
    assert is_job_ml_related("Backend Developer", "Building APIs with ML integration", ["Python"]) is True


def test_compute_deterministic_score_with_ml():
    # Weights: 40% skills, 25% exp, 10% edu, 15% overall, 10% ML
    # 0.40*100 + 0.25*100 + 0.10*100 + 0.15*100 + 0.10*100 = 100
    sub_scores = {
        "skills_match": 100.0,
        "experience_relevance": 100.0,
        "education_fit": 100.0,
        "overall_relevance": 100.0,
        "ml_project_quality": 100.0,
    }
    breakdown = compute_deterministic_score(
        required_skills=["Python", "FastAPI"],
        required_experience_years=3,
        candidate_skills=["python", "fastapi"],
        candidate_years=5.0,
        gemini_match_score=100.0,
        sub_scores=sub_scores,
        has_ml_work=True,
        job_title="Senior AI Engineer",
        job_description="Develop LLM applications and APIs",
    )

    assert breakdown.skills_match == 100.0
    assert breakdown.experience_relevance == 100.0
    assert breakdown.education_fit == 100.0
    assert breakdown.overall_relevance == 100.0
    assert breakdown.ml_project_quality == 100.0
    assert breakdown.final_score == 100
    assert breakdown.recommendation == "Shortlist"
    assert breakdown.ml_redistributed is False


def test_compute_deterministic_score_ml_redistribution():
    # When no ML work: 10% is redistributed proportionally over the remaining 90%
    # Sub-scores: skills=90, exp=80, edu=70, overall=85, ml=None
    # (0.40*90 + 0.25*80 + 0.10*70 + 0.15*85) / 0.90
    # = (36 + 20 + 7 + 12.75) / 0.90 = 75.75 / 0.90 = 84.167 -> 84
    sub_scores = {
        "skills_match": 90.0,
        "experience_relevance": 80.0,
        "education_fit": 70.0,
        "overall_relevance": 85.0,
        "ml_project_quality": None,
    }
    breakdown = compute_deterministic_score(
        required_skills=["React", "TypeScript"],
        required_experience_years=3,
        candidate_skills=["React", "TypeScript"],
        candidate_years=4.0,
        gemini_match_score=85.0,
        sub_scores=sub_scores,
        has_ml_work=False,
        job_title="Frontend Developer",
        job_description="React web apps",
    )

    assert breakdown.final_score == 84
    assert breakdown.recommendation == "Shortlist"
    assert breakdown.ml_project_quality is None
    assert breakdown.ml_redistributed is True


def test_exact_recommendation_thresholds():
    # Shortlist >= 75
    sub_shortlist = {
        "skills_match": 80.0,
        "experience_relevance": 75.0,
        "education_fit": 70.0,
        "overall_relevance": 75.0,
    }
    # (0.4*80 + 0.25*75 + 0.1*70 + 0.15*75)/0.9 = (32 + 18.75 + 7 + 11.25)/0.9 = 69 / 0.9 = 76.67 -> 77
    b_shortlist = compute_deterministic_score(
        required_skills=["Go"],
        required_experience_years=2,
        candidate_skills=["Go"],
        sub_scores=sub_shortlist,
    )
    assert b_shortlist.final_score >= 75
    assert b_shortlist.recommendation == "Shortlist"

    # Maybe: 50 - 74
    sub_maybe = {
        "skills_match": 60.0,
        "experience_relevance": 55.0,
        "education_fit": 50.0,
        "overall_relevance": 55.0,
    }
    # (0.4*60 + 0.25*55 + 0.1*50 + 0.15*55)/0.9 = (24 + 13.75 + 5 + 8.25)/0.9 = 51 / 0.9 = 56.67 -> 57
    b_maybe = compute_deterministic_score(
        required_skills=["Go"],
        required_experience_years=2,
        candidate_skills=["Go"],
        sub_scores=sub_maybe,
    )
    assert 50 <= b_maybe.final_score < 75
    assert b_maybe.recommendation == "Maybe"

    # Reject: < 50
    sub_reject = {
        "skills_match": 20.0,
        "experience_relevance": 20.0,
        "education_fit": 30.0,
        "overall_relevance": 20.0,
    }
    # (0.4*20 + 0.25*20 + 0.1*30 + 0.15*20)/0.9 = (8 + 5 + 3 + 3)/0.9 = 19 / 0.9 = 21.1 -> 21
    b_reject = compute_deterministic_score(
        required_skills=["Go"],
        required_experience_years=2,
        candidate_skills=[],
        sub_scores=sub_reject,
    )
    assert b_reject.final_score < 50
    assert b_reject.recommendation == "Reject"
