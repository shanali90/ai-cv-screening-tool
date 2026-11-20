"""Deterministic multi-factor candidate scoring service.

Scoring weights:
- Skills Match: 40% (0.40)
- Experience Relevance: 25% (0.25)
- Education Fit: 10% (0.10)
- Overall Relevance: 15% (0.15)
- ML Project Quality: 10% (0.10) - if CV has no ML work or job is not ML-related,
  this 10% is redistributed proportionally over the other 90% (divided by 0.90).

Recommendation Thresholds:
- Shortlist: final_score >= 75
- Maybe: final_score between 50 and 74
- Reject: final_score < 50
"""

import re
from typing import Any, Dict, List, Optional, Set, Tuple
from pydantic import BaseModel

from app.config import (
    RECOMMENDATION_MAYBE,
    RECOMMENDATION_REJECT,
    RECOMMENDATION_SHORTLIST,
    SCORE_THRESHOLD_MAYBE,
    SCORE_THRESHOLD_SHORTLIST,
    WEIGHT_EDUCATION,
    WEIGHT_EXPERIENCE,
    WEIGHT_ML_PROJECT,
    WEIGHT_OVERALL,
    WEIGHT_SKILLS,
)


class ScoreBreakdown(BaseModel):
    """Detailed multi-factor score breakdown for UI display and auditing."""
    skills_match: float
    experience_relevance: float
    education_fit: float
    overall_relevance: float
    ml_project_quality: Optional[float] = None
    final_score: int
    recommendation: str  # "Shortlist", "Maybe", "Reject"
    matched_skills: List[str]
    missing_skills: List[str]
    ml_redistributed: bool = False

    # Backwards-compatibility aliases for legacy fields
    skill_score: float = 0.0
    experience_score: float = 0.0
    ai_score: float = 0.0


# Technical synonym groups (all entries in a set resolve to the same canonical key)
SYNONYM_GROUPS: List[Set[str]] = [
    {"react", "reactjs", "react.js"},
    {"react native", "reactnative"},
    {"node", "nodejs", "node.js"},
    {"typescript", "ts"},
    {"javascript", "js", "es6", "ecmascript"},
    {"python", "python3", "py"},
    {"postgres", "postgresql", "psql"},
    {"mongo", "mongodb"},
    {"docker", "containerization", "containers"},
    {"kubernetes", "k8s"},
    {"aws", "amazon web services"},
    {"gcp", "google cloud", "google cloud platform"},
    {"azure", "microsoft azure"},
    {"vue", "vuejs", "vue.js"},
    {"angular", "angularjs"},
    {"graphql", "gql"},
    {"rest", "restful", "rest api", "rest apis", "restful apis"},
    {"ci/cd", "cicd", "continuous integration"},
    {"golang", "go", "go lang"},
    {"tailwind", "tailwindcss", "tailwind css"},
    {"fastapi", "fast api"},
    {"nextjs", "next.js", "next"},
    {"express", "expressjs", "express.js"},
    {"sql", "relational database", "rdbms"},
    {"c#", "csharp", "c sharp", ".net", "dotnet"},
    {"c++", "cpp"},
]

# Precompute lookup map
SYNONYM_LOOKUP: Dict[str, str] = {}
for group in SYNONYM_GROUPS:
    canonical = sorted(list(group))[0]
    for variant in group:
        SYNONYM_LOOKUP[variant.lower().strip()] = canonical


def normalize_skill_token(skill: str) -> str:
    """Normalize skill string by lowering, stripping, and mapping to canonical synonym."""
    cleaned = skill.lower().strip()
    if cleaned in SYNONYM_LOOKUP:
        return SYNONYM_LOOKUP[cleaned]
    simplified = re.sub(r"[\.\-_/\s]+", "", cleaned)
    if simplified in SYNONYM_LOOKUP:
        return SYNONYM_LOOKUP[simplified]
    return cleaned


def match_skills(
    required_skills: List[str],
    candidate_skills: List[str],
) -> Tuple[List[str], List[str]]:
    """Compare required skills against candidate skills with synonym awareness.

    Returns
    -------
    Tuple[List[str], List[str]]
        (matched_skills, missing_skills) using the original required skill casing.
    """
    if not required_skills:
        return [], []

    norm_candidate_tokens = {normalize_skill_token(s) for s in candidate_skills}
    norm_candidate_raw = {s.lower().strip() for s in candidate_skills}

    matched: List[str] = []
    missing: List[str] = []

    for req in required_skills:
        req_norm = normalize_skill_token(req)
        req_raw = req.lower().strip()

        is_match = (
            req_norm in norm_candidate_tokens
            or req_raw in norm_candidate_raw
            or any(req_norm in c for c in norm_candidate_tokens if len(req_norm) > 2)
            or any(c in req_norm for c in norm_candidate_tokens if len(c) > 2)
        )

        if is_match:
            matched.append(req)
        else:
            missing.append(req)

    return matched, missing


def is_job_ml_related(
    job_title: str,
    job_description: str,
    required_skills: List[str],
) -> bool:
    """Determine whether a job opening involves Machine Learning or AI."""
    ml_keywords = {
        "ml", "machine learning", "ai", "artificial intelligence", "deep learning",
        "nlp", "computer vision", "llm", "neural", "pytorch", "tensorflow",
        "data science", "data scientist", "generative ai", "genai", "prompt engineering",
    }
    corpus = f"{job_title} {job_description} {' '.join(required_skills)}".lower()
    return any(re.search(r"\b" + re.escape(kw) + r"\b", corpus) for kw in ml_keywords)


def score_to_recommendation(score: float | int | None) -> str | None:
    """Derive recommendation strictly from final score in ONE canonical place.

    - >= 75: Shortlist
    - 50 - 74: Maybe
    - < 50: Reject
    """
    if score is None:
        return None
    if score >= SCORE_THRESHOLD_SHORTLIST:
        return RECOMMENDATION_SHORTLIST  # "Shortlist"
    if score >= SCORE_THRESHOLD_MAYBE:
        return RECOMMENDATION_MAYBE      # "Maybe"
    return RECOMMENDATION_REJECT         # "Reject"


def compute_deterministic_score(
    required_skills: List[str],
    required_experience_years: int,
    candidate_skills: List[str],
    candidate_years: float | None = None,
    gemini_match_score: float = 0.0,
    sub_scores: Optional[Dict[str, Any]] = None,
    has_ml_work: bool = False,
    job_title: str = "",
    job_description: str = "",
) -> ScoreBreakdown:
    """Compute deterministic weighted candidate score.

    Weights:
    - skills_match: 40% (0.40)
    - experience_relevance: 25% (0.25)
    - education_fit: 10% (0.10)
    - overall_relevance: 15% (0.15)
    - ml_project_quality: 10% (0.10)

    If the candidate has no ML work OR the job is not ML-related, the 10% ML weight
    is redistributed proportionally over the remaining 90%.

    Recommendations:
    - >= 75: Shortlist
    - 50 - 74: Maybe
    - < 50: Reject
    """
    matched, missing = match_skills(required_skills, candidate_skills)

    # 1. Skills Match (40%)
    if sub_scores and "skills_match" in sub_scores and sub_scores["skills_match"] is not None:
        s_skills = float(sub_scores["skills_match"])
    else:
        skill_ratio = len(matched) / len(required_skills) if required_skills else 1.0
        s_skills = skill_ratio * 100.0
    s_skills = max(0.0, min(100.0, s_skills))

    # 2. Experience Relevance (25%)
    if sub_scores and "experience_relevance" in sub_scores and sub_scores["experience_relevance"] is not None:
        s_exp = float(sub_scores["experience_relevance"])
    else:
        years = candidate_years if candidate_years is not None else 0.0
        if required_experience_years <= 0:
            exp_ratio = 1.0
        else:
            exp_ratio = min(max(years / float(required_experience_years), 0.0), 1.0)
        s_exp = exp_ratio * 100.0
    s_exp = max(0.0, min(100.0, s_exp))

    # 3. Education Fit (10%)
    if sub_scores and "education_fit" in sub_scores and sub_scores["education_fit"] is not None:
        s_edu = float(sub_scores["education_fit"])
    else:
        s_edu = 75.0  # Reasonable default when sub_scores not supplied
    s_edu = max(0.0, min(100.0, s_edu))

    # 4. Overall Relevance (15%)
    if sub_scores and "overall_relevance" in sub_scores and sub_scores["overall_relevance"] is not None:
        s_overall = float(sub_scores["overall_relevance"])
    else:
        s_overall = float(gemini_match_score)
    s_overall = max(0.0, min(100.0, s_overall))

    # 5. ML Project Quality (10%)
    # Only active if candidate has ML work AND the job is ML-related
    job_is_ml = is_job_ml_related(job_title, job_description, required_skills) if (job_title or job_description) else True
    raw_ml = sub_scores.get("ml_project_quality") if sub_scores else None

    if has_ml_work and job_is_ml and raw_ml is not None:
        s_ml: Optional[float] = max(0.0, min(100.0, float(raw_ml)))
        ml_redistributed = False
    else:
        s_ml = None
        ml_redistributed = True

    # 6. Weighted Final Score Computation
    if s_ml is not None:
        final_weighted = (
            (WEIGHT_SKILLS * s_skills)
            + (WEIGHT_EXPERIENCE * s_exp)
            + (WEIGHT_EDUCATION * s_edu)
            + (WEIGHT_OVERALL * s_overall)
            + (WEIGHT_ML_PROJECT * s_ml)
        )
    else:
        # Redistribute 10% proportionally over the remaining 90% (base = 0.90)
        base = 1.0 - WEIGHT_ML_PROJECT
        final_weighted = (
            (WEIGHT_SKILLS * s_skills)
            + (WEIGHT_EXPERIENCE * s_exp)
            + (WEIGHT_EDUCATION * s_edu)
            + (WEIGHT_OVERALL * s_overall)
        ) / base

    final_score = int(round(final_weighted))
    final_score = max(0, min(100, final_score))

    # 7. Exact Recommendation derived canonical single source
    recommendation = score_to_recommendation(final_score) or RECOMMENDATION_REJECT

    return ScoreBreakdown(
        skills_match=round(s_skills, 1),
        experience_relevance=round(s_exp, 1),
        education_fit=round(s_edu, 1),
        overall_relevance=round(s_overall, 1),
        ml_project_quality=round(s_ml, 1) if s_ml is not None else None,
        final_score=final_score,
        recommendation=recommendation,
        matched_skills=matched,
        missing_skills=missing,
        ml_redistributed=ml_redistributed,
        # Backwards compatibility
        skill_score=round(s_skills, 1),
        experience_score=round(s_exp, 1),
        ai_score=round(s_overall, 1),
    )
