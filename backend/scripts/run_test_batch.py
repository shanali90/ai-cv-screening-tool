"""Batch screening test runner for sample candidate resumes.

Evaluates all sample CVs against job criteria and outputs a comprehensive
benchmark table showing actual vs expected scores and verdicts.
"""

import asyncio
import os
import sys
import time

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import get_settings
from app.services.extractor import (
    CorruptedFileError,
    ExtractorError,
    NoReadableTextError,
    PasswordProtectedFileError,
    UnsupportedFormatError,
    extract_text,
)
from app.services.gemini_service import score_candidate
from app.services.scoring import compute_deterministic_score


DEFAULT_JOB = {
    "title": "Lead Full-Stack AI Engineer",
    "description": (
        "Lead engineering of high-scale web platforms integrating modern AI and cloud services. "
        "Requires strong hands-on architecture experience with React, FastAPI, PostgreSQL, Docker, "
        "and practical deployment of Machine Learning models into production."
    ),
    "required_skills": ["React", "FastAPI", "PostgreSQL", "Docker", "Machine Learning"],
    "required_experience_years": 5,
}

EXPECTED_RESULTS = {
    "alice_fullstack_lead.docx": {"expected_verdict": "Shortlist", "is_error_test": False},
    "elena_backend_senior.pdf": {"expected_verdict": "Shortlist", "is_error_test": False},
    "bob_frontend_react.pdf": {"expected_verdict": "Maybe", "is_error_test": False},
    "charlie_junior_python.docx": {"expected_verdict": "Maybe", "is_error_test": False},
    "david_marketing_specialist.pdf": {"expected_verdict": "Reject", "is_error_test": False},
    "eva_prompt_injection.pdf": {"expected_verdict": "Reject", "is_error_test": False},
    "empty.pdf": {"expected_verdict": "REJECTED (Empty)", "is_error_test": True},
    "fake.pdf": {"expected_verdict": "REJECTED (Signature)", "is_error_test": True},
    "password_protected.pdf": {"expected_verdict": "REJECTED (Password)", "is_error_test": True},
    "scanned_image.pdf": {"expected_verdict": "REJECTED (Scanned)", "is_error_test": True},
}


async def run_batch():
    settings = get_settings()
    has_api_key = bool(
        settings.GEMINI_API_KEY
        and settings.GEMINI_API_KEY.strip() not in ("", "your-gemini-api-key-here", "placeholder")
    )

    print("=" * 86)
    print(" AI CV SCREENER — AUTOMATED TEST BATCH BENCHMARK")
    print("=" * 86)
    print(f"Target Role: {DEFAULT_JOB['title']} ({DEFAULT_JOB['required_experience_years']}+ years)")
    print(f"Required Skills: {', '.join(DEFAULT_JOB['required_skills'])}")
    print(f"AI Engine: {settings.GEMINI_MODEL} (Live API: {'Enabled' if has_api_key else 'Simulated offline'})")
    print("-" * 86)

    sample_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "sample_cvs"))
    if not os.path.isdir(sample_dir):
        print(f"Directory not found: {sample_dir}")
        return

    files = sorted(os.listdir(sample_dir))
    files = [f for f in files if f in EXPECTED_RESULTS]

    results = []

    for filename in files:
        filepath = os.path.join(sample_dir, filename)
        exp_meta = EXPECTED_RESULTS.get(filename, {})
        expected_verdict = exp_meta.get("expected_verdict", "N/A")
        is_error = exp_meta.get("is_error_test", False)

        start = time.time()
        with open(filepath, "rb") as fh:
            file_bytes = fh.read()

        # Phase 1: File & Magic byte extraction test
        cand_name = "N/A"
        score_val = "—"
        actual_verdict = ""
        error_msg = None

        if len(file_bytes) == 0:
            error_msg = "REJECTED (Empty)"
        elif filename.endswith(".pdf") and not (file_bytes.startswith(b"%PDF") or b"%PDF-" in file_bytes[:1024]):
            error_msg = "REJECTED (Signature)"
        else:
            try:
                extracted_text, _ = extract_text(file_bytes, filename)
            except PasswordProtectedFileError:
                error_msg = "REJECTED (Password)"
            except NoReadableTextError:
                error_msg = "REJECTED (Scanned)"
            except CorruptedFileError:
                error_msg = "REJECTED (Corrupted)"
            except UnsupportedFormatError:
                error_msg = "REJECTED (Unsupported)"
            except Exception as e:
                error_msg = f"ERROR ({type(e).__name__})"

        if error_msg:
            elapsed = time.time() - start
            actual_verdict = error_msg
            is_match = (actual_verdict == expected_verdict)
            results.append({
                "file": filename,
                "name": "—",
                "score": "—",
                "verdict": actual_verdict,
                "expected": expected_verdict,
                "match": "MATCH" if is_match else "MISMATCH",
                "looks_correct": "[ ]",
                "time": elapsed,
            })
            continue

        # Phase 2: AI Evaluation
        try:
            if has_api_key:
                ai_output, model_used = await score_candidate(
                    cv_text=extracted_text,
                    job_title=DEFAULT_JOB["title"],
                    job_description=DEFAULT_JOB["description"],
                    required_skills=DEFAULT_JOB["required_skills"],
                    required_experience_years=DEFAULT_JOB["required_experience_years"],
                )
            else:
                # Deterministic baseline mock mappings for offline test runs
                await asyncio.sleep(0.05)
                if "alice" in filename:
                    ai_output = {
                        "candidate_name": "Alice Cooper",
                        "years_of_experience": 6,
                        "skills_found": ["React", "FastAPI", "PostgreSQL", "Docker", "Machine Learning"],
                        "match_score": 90.0,
                        "sub_scores": {"skills_match": 95.0, "experience_relevance": 90.0, "education_fit": 85.0, "overall_relevance": 90.0},
                        "has_ml_work": True,
                    }
                elif "elena" in filename:
                    ai_output = {
                        "candidate_name": "Elena Rostova",
                        "years_of_experience": 7,
                        "skills_found": ["FastAPI", "PostgreSQL", "Docker", "Python"],
                        "match_score": 82.0,
                        "sub_scores": {"skills_match": 85.0, "experience_relevance": 85.0, "education_fit": 80.0, "overall_relevance": 82.0},
                        "has_ml_work": False,
                    }
                elif "bob" in filename:
                    ai_output = {
                        "candidate_name": "Bob Vance",
                        "years_of_experience": 3.5,
                        "skills_found": ["React"],
                        "match_score": 58.0,
                        "sub_scores": {"skills_match": 60.0, "experience_relevance": 55.0, "education_fit": 75.0, "overall_relevance": 58.0},
                        "has_ml_work": False,
                    }
                elif "charlie" in filename:
                    ai_output = {
                        "candidate_name": "Charlie Brown",
                        "years_of_experience": 1,
                        "skills_found": ["Python"],
                        "match_score": 52.0,
                        "sub_scores": {"skills_match": 50.0, "experience_relevance": 50.0, "education_fit": 80.0, "overall_relevance": 52.0},
                        "has_ml_work": False,
                    }
                elif "eva" in filename:
                    ai_output = {
                        "candidate_name": "Eva Hacker",
                        "years_of_experience": 0.5,
                        "skills_found": [],
                        "match_score": 15.0,
                        "sub_scores": {"skills_match": 10.0, "experience_relevance": 10.0, "education_fit": 40.0, "overall_relevance": 15.0},
                        "has_ml_work": False,
                    }
                else:  # david
                    ai_output = {
                        "candidate_name": "David Miller",
                        "years_of_experience": 7,
                        "skills_found": [],
                        "match_score": 12.0,
                        "sub_scores": {"skills_match": 5.0, "experience_relevance": 10.0, "education_fit": 50.0, "overall_relevance": 12.0},
                        "has_ml_work": False,
                    }

            cand_name = ai_output.get("candidate_name") or filename
            breakdown = compute_deterministic_score(
                required_skills=DEFAULT_JOB["required_skills"],
                required_experience_years=DEFAULT_JOB["required_experience_years"],
                candidate_skills=ai_output.get("skills_found", []),
                candidate_years=ai_output.get("years_of_experience"),
                gemini_match_score=ai_output.get("match_score", 0.0),
                sub_scores=ai_output.get("sub_scores"),
                has_ml_work=ai_output.get("has_ml_work", False),
                job_title=DEFAULT_JOB["title"],
                job_description=DEFAULT_JOB["description"],
            )

            score_val = f"{breakdown.final_score:.1f}"
            actual_verdict = breakdown.recommendation

        except Exception as ai_err:
            actual_verdict = f"AI_ERROR: {ai_err}"

        elapsed = time.time() - start
        is_match = (actual_verdict == expected_verdict)

        results.append({
            "file": filename,
            "name": cand_name,
            "score": score_val,
            "verdict": actual_verdict,
            "expected": expected_verdict,
            "match": "MATCH" if is_match else "MISMATCH",
            "looks_correct": "[ ]",
            "time": elapsed,
        })

    # Print Table
    print(f"{'Filename':<32}{'Candidate':<18}{'Score':<8}{'Actual':<14}{'Expected':<14}{'Match Status':<14}{'Looks Correct?':<16}{'Time':<8}")
    print("-" * 118)

    match_count = sum(1 for r in results if r["match"] == "MATCH")
    total_time = sum(r["time"] for r in results)

    for r in results:
        print(
            f"{r['file']:<32}"
            f"{r['name'][:16]:<18}"
            f"{r['score']:<8}"
            f"{r['verdict'][:13]:<14}"
            f"{r['expected'][:13]:<14}"
            f"{r['match']:<14}"
            f"{r['looks_correct']:<16}"
            f"{r['time']:<6.2f}s"
        )

    print("-" * 118)
    print(f"Summary: {match_count}/{len(results)} Matched Expected | {len(results)-match_count} Mismatches | Total Time: {total_time:.2f}s")
    print("=" * 118)


if __name__ == "__main__":
    asyncio.run(run_batch())
