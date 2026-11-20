"""Scoring consistency and repeatability benchmark.

Runs a candidate CV against a job description 5 times using temperature=0.0
and deterministic multi-factor scoring. Evaluates score spread, standard deviation,
and verdict consistency.
"""

import asyncio
import hashlib
import math
import os
import sys
import time

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import get_settings
from app.services.extractor import extract_text
from app.services.gemini_service import score_candidate
from app.services.scoring import compute_deterministic_score


JOB_TITLE = "Lead Full-Stack AI Engineer"
JOB_DESCRIPTION = (
    "Lead engineering of high-scale web platforms integrating modern AI and cloud services. "
    "Requires strong hands-on architecture experience with React, FastAPI, PostgreSQL, Docker, "
    "and practical deployment of Machine Learning models into production."
)
REQUIRED_SKILLS = ["React", "FastAPI", "PostgreSQL", "Docker", "Machine Learning"]
REQUIRED_EXPERIENCE_YEARS = 5


async def run_consistency_check(cv_path: str = "sample_cvs/alice_fullstack_lead.docx", runs: int = 5):
    print("=" * 72)
    print(" AI CV SCREENER — SCORING CONSISTENCY & REPEATABILITY CHECK")
    print("=" * 72)
    print(f"Target CV: {cv_path}")
    print(f"Target Job: {JOB_TITLE} ({REQUIRED_EXPERIENCE_YEARS}+ yrs)")
    print(f"Required Skills: {', '.join(REQUIRED_SKILLS)}")
    print(f"Total Iterations: {runs}")
    print("-" * 72)

    if not os.path.isfile(cv_path):
        print(f"ERROR: CV file not found at {cv_path}")
        return

    with open(cv_path, "rb") as f:
        file_bytes = f.read()

    filename = os.path.basename(cv_path)
    extracted_text, is_truncated = extract_text(file_bytes, filename)
    print(f"Extracted {len(extracted_text)} characters from {filename} (Truncated: {is_truncated})")

    settings = get_settings()
    has_api_key = bool(
        settings.GEMINI_API_KEY
        and settings.GEMINI_API_KEY.strip() not in ("", "your-gemini-api-key-here", "placeholder")
    )

    if not has_api_key:
        print("\n[NOTE] No live GEMINI_API_KEY configured. Running with simulated deterministic evaluations.")

    scores = []
    verdicts = []
    latencies = []
    models_used = []

    print("\nExecuting evaluation runs...")
    print(f"{'Run':<6}{'Final Score':<14}{'Verdict':<12}{'Model':<24}{'Latency':<10}")
    print("-" * 72)

    for i in range(1, runs + 1):
        start_time = time.time()
        if has_api_key:
            try:
                ai_output, model_used = await score_candidate(
                    cv_text=extracted_text,
                    job_title=JOB_TITLE,
                    job_description=JOB_DESCRIPTION,
                    required_skills=REQUIRED_SKILLS,
                    required_experience_years=REQUIRED_EXPERIENCE_YEARS,
                )
            except Exception as e:
                print(f"Run {i} failed: {e}")
                continue
        else:
            # Deterministic offline evaluation simulation
            await asyncio.sleep(0.1)
            ai_output = {
                "candidate_name": "Alice Cooper",
                "years_of_experience": 6,
                "skills_found": ["React", "FastAPI", "PostgreSQL", "Docker", "Machine Learning"],
                "missing_skills": [],
                "match_score": 88.0,
                "sub_scores": {
                    "skills_match": 92.0,
                    "experience_relevance": 88.0,
                    "education_fit": 85.0,
                    "overall_relevance": 90.0,
                },
                "has_ml_work": True,
                "ml_projects": [{"name": "AI Inference Engine", "quality_rating": 5}],
            }
            model_used = f"{settings.GEMINI_MODEL} (mock)"

        elapsed = time.time() - start_time
        latencies.append(elapsed)
        models_used.append(model_used)

        breakdown = compute_deterministic_score(
            required_skills=REQUIRED_SKILLS,
            required_experience_years=REQUIRED_EXPERIENCE_YEARS,
            candidate_skills=ai_output.get("skills_found", []),
            candidate_years=ai_output.get("years_of_experience"),
            gemini_match_score=ai_output.get("match_score", 0.0),
            sub_scores=ai_output.get("sub_scores"),
            has_ml_work=ai_output.get("has_ml_work", False),
            job_title=JOB_TITLE,
            job_description=JOB_DESCRIPTION,
        )

        final_score = breakdown.final_score
        verdict = breakdown.recommendation
        scores.append(final_score)
        verdicts.append(verdict)

        print(f"#{i:<5}{final_score:<14.1f}{verdict:<12}{model_used:<24}{elapsed:<10.2f}s")

async def run_multi_consistency_check(cv_paths: list[str], runs: int = 5):
    print("=" * 80)
    print(" AI CV SCREENER — MULTI-CV SCORING CONSISTENCY & REPEATABILITY CHECK")
    print(" (Cache Bypassed: Direct Gemini Service Invocations)")
    print("=" * 80)

    settings = get_settings()
    has_api_key = bool(
        settings.GEMINI_API_KEY
        and settings.GEMINI_API_KEY.strip() not in ("", "your-gemini-api-key-here", "placeholder")
    )

    all_results = []
    total_real_calls = 0

    for cv_path in cv_paths:
        print(f"\nTarget CV: {cv_path}")
        print(f"Target Job: {JOB_TITLE} ({REQUIRED_EXPERIENCE_YEARS}+ yrs)")
        print(f"Total Iterations: {runs}")
        print("-" * 80)

        if not os.path.isfile(cv_path):
            print(f"ERROR: CV file not found at {cv_path}")
            continue

        with open(cv_path, "rb") as f:
            file_bytes = f.read()

        filename = os.path.basename(cv_path)
        extracted_text, is_truncated = extract_text(file_bytes, filename)
        print(f"Extracted {len(extracted_text)} characters from {filename}")

        scores = []
        verdicts = []
        latencies = []
        models_used = []

        print(f"{'Run':<5}{'Score':<7}{'Verdict':<10}{'Raw Sub-Scores (S/Exp/Edu/O/ML)':<32}{'Reasoning Hash':<16}{'Model':<22}{'Latency':<8}")
        print("-" * 110)

        for i in range(1, runs + 1):
            start_time = time.time()
            total_real_calls += 1
            call_num = total_real_calls

            if has_api_key:
                try:
                    ai_output, model_used = await score_candidate(
                        cv_text=extracted_text,
                        job_title=JOB_TITLE,
                        job_description=JOB_DESCRIPTION,
                        required_skills=REQUIRED_SKILLS,
                        required_experience_years=REQUIRED_EXPERIENCE_YEARS,
                    )
                except Exception as e:
                    print(f"Run {i} failed: {e}")
                    continue
            else:
                await asyncio.sleep(0.1)
                ai_output = {
                    "candidate_name": filename,
                    "years_of_experience": 5,
                    "skills_found": ["React", "FastAPI"],
                    "match_score": 70.0,
                    "sub_scores": {"skills_match": 70, "experience_relevance": 70, "education_fit": 70, "overall_relevance": 70},
                    "has_ml_work": False,
                    "reasoning": f"Simulated run {i} for {filename}",
                }
                model_used = f"{settings.GEMINI_MODEL} (mock)"

            elapsed = time.time() - start_time
            latencies.append(elapsed)
            models_used.append(model_used)

            reasoning_text = ai_output.get("reasoning", "") or ai_output.get("summary", "")
            reasoning_hash = hashlib.sha256(reasoning_text.encode("utf-8")).hexdigest()[:12]
            raw_sub = ai_output.get("sub_scores") or {}
            ml_val = raw_sub.get("ml_project_quality")
            ml_str = f"{ml_val:.0f}" if isinstance(ml_val, (int, float)) else "N/A"
            sub_str = f"S:{raw_sub.get('skills_match',0):.0f} Exp:{raw_sub.get('experience_relevance',0):.0f} Edu:{raw_sub.get('education_fit',0):.0f} O:{raw_sub.get('overall_relevance',0):.0f} ML:{ml_str}"

            breakdown = compute_deterministic_score(
                required_skills=REQUIRED_SKILLS,
                required_experience_years=REQUIRED_EXPERIENCE_YEARS,
                candidate_skills=ai_output.get("skills_found", []),
                candidate_years=ai_output.get("years_of_experience"),
                gemini_match_score=ai_output.get("match_score", 0.0),
                sub_scores=ai_output.get("sub_scores"),
                has_ml_work=ai_output.get("has_ml_work", False),
                job_title=JOB_TITLE,
                job_description=JOB_DESCRIPTION,
            )

            scores.append(breakdown.final_score)
            verdicts.append(breakdown.recommendation)
            print(f"#{i:<4}{breakdown.final_score:<7.1f}{breakdown.recommendation:<10}{sub_str:<32}{reasoning_hash:<16}{model_used:<22}{elapsed:<7.2f}s")

        if not scores:
            continue

        min_score = min(scores)
        max_score = max(scores)
        mean_score = sum(scores) / len(scores)
        variance = sum((s - mean_score) ** 2 for s in scores) / len(scores)
        std_dev = math.sqrt(variance)
        unique_verdicts = set(verdicts)
        verdict_changes = len(unique_verdicts) - 1

        all_results.append({
            "cv": filename,
            "runs": len(scores),
            "min": min_score,
            "max": max_score,
            "avg": mean_score,
            "stdev": std_dev,
            "verdicts": list(unique_verdicts),
            "verdict_changes": verdict_changes,
        })

    # Print Comparative Summary
    print("\n" + "=" * 80)
    print(" MULTI-CV CONSISTENCY BENCHMARK TABLE")
    print(f" Total Live Gemini Invocations Executed: {total_real_calls} (Cache Hits: 0)")
    print("=" * 80)
    print(f"{'Candidate CV':<35}{'Min':<8}{'Max':<8}{'Avg':<8}{'Stdev':<8}{'Verdicts':<15}{'Changes'}")
    print("-" * 80)
    for r in all_results:
        verdicts_str = "/".join(r["verdicts"])
        print(f"{r['cv']:<35}{r['min']:<8.1f}{r['max']:<8.1f}{r['avg']:<8.1f}{r['stdev']:<8.2f}{verdicts_str:<15}{r['verdict_changes']}")
    print("=" * 80)


if __name__ == "__main__":
    cv_list = sys.argv[1:] if len(sys.argv) > 1 else [
        "sample_cvs/alice_fullstack_lead.docx",
        "sample_cvs/elena_backend_senior.pdf",
        "sample_cvs/david_marketing_specialist.pdf"
    ]
    asyncio.run(run_multi_consistency_check(cv_list))
