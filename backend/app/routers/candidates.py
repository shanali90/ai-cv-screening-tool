"""Candidate screening and management router."""

from datetime import datetime, timezone
import hashlib
import math
from pathlib import Path
import re
from typing import List, Optional, Union

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models import Candidate, Job, User
from app.routers.auth import limiter
from app.schemas import (
    AiHealthResponse,
    BatchUploadResponse,
    CandidateDetailResponse,
    CandidateListItemResponse,
    CandidateReviewRequest,
    CandidateUploadResult,
    JobCandidateStats,
    MessageResponse,
    PaginatedCandidateListResponse,
)
from app.security import get_current_user
from app.services.extractor import (
    ExtractorError,
    extract_text,
)
from app.services.gemini_service import (
    GeminiQuotaError,
    GeminiServiceError,
    check_ai_health_cached,
    score_candidate,
    test_gemini_connection,
)
from app.services.sanitizer import sanitize_data, sanitize_text
from app.services.scoring import compute_deterministic_score, score_to_recommendation

router = APIRouter()


def _calculate_sha256(data: bytes) -> str:
    """Compute hex SHA-256 digest of binary data."""
    return hashlib.sha256(data).hexdigest()


# ── AI Health Check ─────────────────────────────────────────────────────────

@router.get(
    "/health/ai",
    response_model=AiHealthResponse,
    summary="Get AI connectivity status (cached unless probe=true is requested)",
)
async def check_ai_health(
    probe: bool = Query(False, description="Whether to trigger an active probe (rate limited to 1/min)"),
    current_user: User = Depends(get_current_user),
) -> AiHealthResponse:
    """Return cached Gemini AI status or trigger a rate-limited manual probe."""
    result = await check_ai_health_cached(probe=probe)
    return AiHealthResponse(**result)


# ── Upload & Screen CVs ──────────────────────────────────────────────────────

@router.post(
    "/jobs/{job_id}/candidates/upload",
    response_model=BatchUploadResponse,
    status_code=status.HTTP_200_OK,
    summary="Upload and screen one or multiple candidate CVs (PDF/DOCX)",
)
@limiter.limit("20/minute")
async def upload_and_screen_candidates(
    request: Request,
    job_id: int,
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> BatchUploadResponse:
    """Upload and screen up to 20 candidate CVs against a specific job.

    Features:
    - Format validation (.pdf, .docx, <= 5MB)
    - Magic byte header verification (%PDF, PK\x03\x04)
    - SHA-256 deduplication and cache hit reuse (unless job version changed)
    - Concurrency-controlled text extraction and Gemini AI evaluation
    - Deterministic multi-factor scoring (40% skills, 25% exp, 10% edu, 15% overall, 10% ML)
    """
    # 1. Verify job exists and belongs to current user
    job = db.scalar(
        select(Job).where(Job.id == job_id, Job.user_id == current_user.id)
    )
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job opening not found or access denied",
        )

    # 2. Validate batch file count
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one file must be uploaded",
        )
    if len(files) > settings.MAX_FILES_PER_REQUEST:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Too many files. Maximum allowed per request is {settings.MAX_FILES_PER_REQUEST}",
        )

    max_size_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    results: List[CandidateUploadResult] = []
    processed_count = 0
    cached_count = 0
    failed_count = 0

    # Process files
    for upload in files:
        raw_name = Path(upload.filename or "unknown.pdf").name
        filename = re.sub(r"[^\w\s.-]", "_", raw_name).strip() or "cv.pdf"
        ext = filename.lower().split(".")[-1] if "." in filename else ""

        if ext not in ("pdf", "docx"):
            failed_count += 1
            results.append(
                CandidateUploadResult(
                    filename=filename,
                    status="failed",
                    error=f"Unsupported file format '.{ext}'. Only PDF and DOCX files are allowed.",
                )
            )
            continue

        # Early rejection using Content-Length / upload.size if available
        if upload.size and upload.size > max_size_bytes:
            failed_count += 1
            results.append(
                CandidateUploadResult(
                    filename=filename,
                    status="failed",
                    error=f"File exceeds maximum size of {settings.MAX_FILE_SIZE_MB}MB",
                )
            )
            continue

        # Stream chunks with early size abort (never buffer whole oversized file in RAM)
        CHUNK_SIZE = 64 * 1024
        chunks = []
        total_read = 0
        is_oversized = False

        try:
            while True:
                chunk = await upload.read(CHUNK_SIZE)
                if not chunk:
                    break
                total_read += len(chunk)
                if total_read > max_size_bytes:
                    is_oversized = True
                    break
                chunks.append(chunk)
        except Exception as e:
            failed_count += 1
            results.append(
                CandidateUploadResult(
                    filename=filename,
                    status="failed",
                    error=f"Could not read uploaded file: {e}",
                )
            )
            continue

        if is_oversized:
            failed_count += 1
            results.append(
                CandidateUploadResult(
                    filename=filename,
                    status="failed",
                    error=f"File exceeds maximum size of {settings.MAX_FILE_SIZE_MB}MB",
                )
            )
            continue

        file_bytes = b"".join(chunks)

        # Reject empty files
        if len(file_bytes) == 0:
            failed_count += 1
            results.append(
                CandidateUploadResult(
                    filename=filename,
                    status="failed",
                    error="File is completely empty (0 bytes). Please upload a valid CV.",
                )
            )
            continue

        # Verify magic byte signatures
        if ext == "pdf" and not (file_bytes.startswith(b"%PDF") or b"%PDF-" in file_bytes[:1024]):
            failed_count += 1
            results.append(
                CandidateUploadResult(
                    filename=filename,
                    status="failed",
                    error="This file is not a real PDF. Please upload a genuine PDF or DOCX file.",
                )
            )
            continue

        if ext == "docx" and not file_bytes.startswith(b"PK\x03\x04"):
            failed_count += 1
            results.append(
                CandidateUploadResult(
                    filename=filename,
                    status="failed",
                    error="Could not read this DOCX. Please check the file is not corrupted.",
                )
            )
            continue

        # Check if AI screening is configured
        if not settings.GEMINI_API_KEY or settings.GEMINI_API_KEY.strip() in ("", "your-gemini-api-key-here", "placeholder"):
            failed_count += 1
            results.append(
                CandidateUploadResult(
                    filename=filename,
                    status="failed",
                    error="AI screening is not configured on this server. Please contact your administrator.",
                )
            )
            continue

        file_hash = _calculate_sha256(file_bytes)

        # 3. Check for existing candidate record (deduplication)
        existing_candidate = db.scalar(
            select(Candidate).where(
                Candidate.job_id == job_id,
                Candidate.file_hash == file_hash,
            )
        )

        if existing_candidate and existing_candidate.status == "completed" and existing_candidate.result_json:
            cached_version = existing_candidate.result_json.get("job_version")
            if cached_version == job.version:
                # Cache hit! Re-use without calling Gemini
                cached_count += 1
                results.append(
                    CandidateUploadResult(
                        filename=filename,
                        status="cached",
                        candidate_id=existing_candidate.id,
                        score=existing_candidate.score,
                        recommendation=existing_candidate.recommendation,
                    )
                )
                continue

        # 4. Extract text
        try:
            extracted_text, is_truncated = extract_text(file_bytes, filename)
            extracted_text = sanitize_text(extracted_text)
        except ExtractorError as ext_err:
            failed_count += 1
            cand = existing_candidate or Candidate(
                job_id=job_id,
                filename=sanitize_text(filename),
                file_hash=file_hash,
            )
            cand.status = "failed"
            cand.error_message = sanitize_text(str(ext_err))
            cand_id = None
            try:
                db.add(cand)
                db.commit()
                cand_id = cand.id
            except Exception as db_err:
                db.rollback()
            results.append(
                CandidateUploadResult(
                    filename=filename,
                    status="failed",
                    candidate_id=cand_id,
                    error=str(ext_err),
                )
            )
            continue
        except Exception as unk_err:
            failed_count += 1
            cand = existing_candidate or Candidate(
                job_id=job_id,
                filename=sanitize_text(filename),
                file_hash=file_hash,
            )
            cand.status = "failed"
            cand.error_message = sanitize_text(f"Extraction failure: {unk_err}")
            cand_id = None
            try:
                db.add(cand)
                db.commit()
                cand_id = cand.id
            except Exception:
                db.rollback()
            results.append(
                CandidateUploadResult(
                    filename=filename,
                    status="failed",
                    candidate_id=cand_id,
                    error=f"Extraction failure: {unk_err}",
                )
            )
            continue

        # Ensure extracted text and filename are fully sanitized before calling Gemini
        extracted_text = sanitize_text(extracted_text)
        filename = sanitize_text(filename)

        # 5. Call Gemini AI Screening with automatic fallback
        try:
            ai_output, model_used = await score_candidate(
                cv_text=extracted_text,
                job_title=job.title,
                job_description=job.description,
                required_skills=job.required_skills,
                required_experience_years=job.required_experience_years,
            )
        except (GeminiQuotaError, GeminiServiceError) as gemini_err:
            failed_count += 1
            err_str = str(gemini_err)
            if (
                isinstance(gemini_err, GeminiQuotaError)
                or "429" in err_str
                or "quota" in err_str.lower()
                or "limit" in err_str.lower()
                or "resource_exhausted" in err_str.lower()
            ):
                err_str = "AI daily limit reached, try again later or use Retry"
            cand = existing_candidate or Candidate(
                job_id=job_id,
                filename=filename,
                file_hash=file_hash,
            )
            cand.status = "failed"
            cand.error_message = sanitize_text(err_str)
            cand.extracted_text = extracted_text
            cand_id = None
            try:
                db.add(cand)
                db.commit()
                cand_id = cand.id
            except Exception as db_err:
                db.rollback()
            results.append(
                CandidateUploadResult(
                    filename=filename,
                    status="failed",
                    candidate_id=cand_id,
                    error=err_str,
                )
            )
            continue
        except Exception as unk_ai_err:
            failed_count += 1
            results.append(
                CandidateUploadResult(
                    filename=filename,
                    status="failed",
                    error=f"Screening error: {unk_ai_err}",
                )
            )
            continue

        # 6. Compute Deterministic Weighted Score (Python)
        candidate_skills = ai_output.get("skills_found", [])
        candidate_years = ai_output.get("years_of_experience")
        raw_ai_score = ai_output.get("match_score", 0.0)
        sub_scores = ai_output.get("sub_scores")
        has_ml = ai_output.get("has_ml_work", False)

        breakdown = compute_deterministic_score(
            required_skills=job.required_skills,
            required_experience_years=job.required_experience_years,
            candidate_skills=candidate_skills,
            candidate_years=candidate_years,
            gemini_match_score=raw_ai_score,
            sub_scores=sub_scores,
            has_ml_work=has_ml,
            job_title=job.title,
            job_description=job.description,
        )

        # Merge breakdown, metadata and model info into result_json (sanitized recursively)
        final_result_payload = sanitize_data({
            **ai_output,
            "job_version": job.version,
            "model_used": model_used,
            "text_truncated": is_truncated,
            "score_breakdown": breakdown.model_dump(),
        })

        # 7. Persist candidate to database (isolated per-candidate try/except)
        try:
            candidate_record = existing_candidate or Candidate(
                job_id=job_id,
                filename=filename,
                file_hash=file_hash,
            )
            candidate_record.extracted_text = extracted_text
            candidate_record.status = "completed"
            candidate_record.error_message = None
            candidate_record.result_json = final_result_payload
            candidate_record.score = float(breakdown.final_score)
            candidate_record.recommendation = sanitize_text(breakdown.recommendation)

            db.add(candidate_record)
            db.commit()
            db.refresh(candidate_record)

            processed_count += 1
            results.append(
                CandidateUploadResult(
                    filename=filename,
                    status="completed",
                    candidate_id=candidate_record.id,
                    score=candidate_record.score,
                    recommendation=candidate_record.recommendation,
                )
            )
        except Exception as db_save_err:
            db.rollback()
            failed_count += 1
            err_msg = f"Database save error: {sanitize_text(str(db_save_err))}"
            results.append(
                CandidateUploadResult(
                    filename=filename,
                    status="failed",
                    error=err_msg,
                )
            )

    return BatchUploadResponse(
        total_files=len(files),
        processed=processed_count,
        failed=failed_count,
        cached=cached_count,
        candidates=results,
    )


# ── List Candidates for a Job ───────────────────────────────────────────────

@router.get(
    "/jobs/{job_id}/candidates",
    response_model=Union[PaginatedCandidateListResponse, List[CandidateListItemResponse]],
    summary="List and filter candidates for a job opening",
)
def list_candidates_for_job(
    job_id: int,
    q: Optional[str] = Query(None, description="Search candidate name, email, or skill"),
    recommendation: Optional[str] = Query(None, description="Filter by recommendation status"),
    min_score: Optional[float] = Query(None, ge=0, le=100, description="Minimum overall score"),
    has_ml_work: Optional[bool] = Query(None, description="Filter candidates with ML experience"),
    sort_by: str = Query("score", pattern="^(score|created_at|name)$"),
    order: str = Query("desc", pattern="^(asc|desc)$"),
    paginate: bool = Query(False, description="Whether to return a paginated response with statistics"),
    page: int = Query(1, ge=1, description="Page number for pagination"),
    page_size: int = Query(25, ge=1, le=100, description="Page size"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Union[PaginatedCandidateListResponse, List[CandidateListItemResponse]]:
    """List screened candidates for a specific job opening with search, filtering, and pagination."""
    job = db.scalar(
        select(Job).where(Job.id == job_id, Job.user_id == current_user.id)
    )
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job opening not found or access denied",
        )

    # 1. Compute stats across all candidates of this job
    all_job_cands = db.scalars(select(Candidate).where(Candidate.job_id == job_id)).all()
    total_cands = len(all_job_cands)
    shortlist_c = 0
    maybe_c = 0
    reject_c = 0
    score_sum = 0.0
    score_count = 0
    score_histogram = [0] * 10  # 10 bins: 0-9, 10-19, ..., 90-100

    for c in all_job_cands:
        eff_rec = c.hr_override_status or c.recommendation
        if eff_rec == "Shortlist":
            shortlist_c += 1
        elif eff_rec == "Maybe":
            maybe_c += 1
        elif eff_rec == "Reject":
            reject_c += 1

        if c.score is not None:
            score_sum += c.score
            score_count += 1
            bin_idx = min(int(c.score // 10), 9)
            score_histogram[bin_idx] += 1

    avg_sc = round(score_sum / score_count, 1) if score_count > 0 else 0.0
    stats = JobCandidateStats(
        total=total_cands,
        shortlist_count=shortlist_c,
        maybe_count=maybe_c,
        reject_count=reject_c,
        avg_score=avg_sc,
        score_histogram=score_histogram,
    )

    # 2. Query candidates for filtering
    query = select(Candidate).where(Candidate.job_id == job_id)

    if recommendation:
        query = query.where(
            (Candidate.hr_override_status == recommendation)
            | ((Candidate.hr_override_status.is_(None)) & (Candidate.recommendation == recommendation))
        )

    if min_score is not None:
        query = query.where(Candidate.score >= min_score)

    if sort_by == "created_at":
        query = query.order_by(Candidate.created_at.desc() if order == "desc" else Candidate.created_at.asc())
    elif sort_by == "score":
        if order == "desc":
            query = query.order_by(desc(Candidate.score).nulls_last())
        else:
            query = query.order_by(Candidate.score.asc().nulls_last())

    candidates = db.scalars(query).all()

    items: List[CandidateListItemResponse] = []
    q_lower = q.lower().strip() if q else None

    for c in candidates:
        r_json = c.result_json or {}
        cand_name = r_json.get("candidate_name")
        cand_email = r_json.get("candidate_email")
        cand_phone = r_json.get("candidate_phone")
        years_exp = r_json.get("years_of_experience")
        breakdown = r_json.get("score_breakdown", {})
        matched_skills = breakdown.get("matched_skills", r_json.get("skills_found", []))
        missing_skills = breakdown.get("missing_skills", r_json.get("missing_skills", []))
        model_used = r_json.get("model_used")
        has_ml = bool(r_json.get("has_ml_work")) or bool(r_json.get("ml_projects"))

        if has_ml_work is not None and has_ml != has_ml_work:
            continue

        if q_lower:
            text_to_match = f"{c.filename} {cand_name or ''} {cand_email or ''} {' '.join(matched_skills)}".lower()
            if q_lower not in text_to_match:
                continue

        items.append(
            CandidateListItemResponse(
                id=c.id,
                job_id=c.job_id,
                job_title=job.title,
                filename=c.filename,
                status=c.status,
                score=c.score,
                recommendation=c.recommendation,
                hr_override_status=c.hr_override_status,
                hr_notes=c.hr_notes,
                reviewed_at=c.reviewed_at,
                reviewed_by_id=c.reviewed_by_id,
                candidate_name=cand_name,
                candidate_email=cand_email,
                candidate_phone=cand_phone,
                years_of_experience=years_exp,
                matched_skills=matched_skills,
                missing_skills=missing_skills,
                has_ml_work=has_ml,
                model_used=model_used,
                created_at=c.created_at,
                error_message=c.error_message,
            )
        )

    if sort_by == "score":
        if order == "desc":
            items.sort(
                key=lambda x: (
                    -float(x.score) if x.score is not None else float("inf"),
                    -float(len(x.matched_skills or [])),
                    -(float(x.years_of_experience) if isinstance(x.years_of_experience, (int, float)) else 0.0),
                    (x.candidate_name or x.filename).lower(),
                )
            )
        else:
            items.sort(
                key=lambda x: (
                    float(x.score) if x.score is not None else float("inf"),
                    float(len(x.matched_skills or [])),
                    (float(x.years_of_experience) if isinstance(x.years_of_experience, (int, float)) else 0.0),
                    (x.candidate_name or x.filename).lower(),
                )
            )
    elif sort_by == "name":
        items.sort(
            key=lambda x: (x.candidate_name or x.filename).lower(),
            reverse=(order == "desc"),
        )

    if paginate:
        total_items = len(items)
        total_pages = max(1, math.ceil(total_items / page_size)) if total_items > 0 else 1
        start_idx = (page - 1) * page_size
        paged_items = items[start_idx : start_idx + page_size]
        return PaginatedCandidateListResponse(
            items=paged_items,
            total=total_items,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            stats=stats,
        )

    return items


# ── List All Candidates Across All Jobs ─────────────────────────────────────

@router.get(
    "/candidates",
    response_model=List[CandidateListItemResponse],
    summary="List all candidates across all jobs for the current user",
)
def list_all_candidates(
    job_id: Optional[int] = Query(None, description="Filter by specific job opening"),
    q: Optional[str] = Query(None, description="Search candidate name, email, skill, or job title"),
    recommendation: Optional[str] = Query(None, description="Filter by recommendation status"),
    min_score: Optional[float] = Query(None, ge=0, le=100, description="Minimum overall score"),
    has_ml_work: Optional[bool] = Query(None, description="Filter candidates with ML experience"),
    sort_by: str = Query("score", pattern="^(score|created_at|name)$"),
    order: str = Query("desc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[CandidateListItemResponse]:
    """List candidates across all job openings owned by the current user."""
    query = (
        select(Candidate, Job.title.label("job_title"))
        .join(Job, Candidate.job_id == Job.id)
        .where(Job.user_id == current_user.id)
    )

    if job_id is not None:
        query = query.where(Candidate.job_id == job_id)

    if recommendation:
        query = query.where(
            (Candidate.hr_override_status == recommendation)
            | ((Candidate.hr_override_status.is_(None)) & (Candidate.recommendation == recommendation))
        )

    if min_score is not None:
        query = query.where(Candidate.score >= min_score)

    if sort_by == "created_at":
        query = query.order_by(Candidate.created_at.desc() if order == "desc" else Candidate.created_at.asc())
    elif sort_by == "score":
        if order == "desc":
            query = query.order_by(desc(Candidate.score).nulls_last())
        else:
            query = query.order_by(Candidate.score.asc().nulls_last())

    rows = db.execute(query).all()

    items: List[CandidateListItemResponse] = []
    q_lower = q.lower().strip() if q else None

    for cand, j_title in rows:
        r_json = cand.result_json or {}
        cand_name = r_json.get("candidate_name")
        cand_email = r_json.get("candidate_email")
        cand_phone = r_json.get("candidate_phone")
        years_exp = r_json.get("years_of_experience")
        breakdown = r_json.get("score_breakdown", {})
        matched_skills = breakdown.get("matched_skills", r_json.get("skills_found", []))
        missing_skills = breakdown.get("missing_skills", r_json.get("missing_skills", []))
        model_used = r_json.get("model_used")
        has_ml = bool(r_json.get("has_ml_work")) or bool(r_json.get("ml_projects"))

        if has_ml_work is not None and has_ml != has_ml_work:
            continue

        if q_lower:
            text_to_match = f"{cand.filename} {j_title} {cand_name or ''} {cand_email or ''} {' '.join(matched_skills)}".lower()
            if q_lower not in text_to_match:
                continue

        items.append(
            CandidateListItemResponse(
                id=cand.id,
                job_id=cand.job_id,
                job_title=j_title,
                filename=cand.filename,
                status=cand.status,
                score=cand.score,
                recommendation=cand.recommendation,
                hr_override_status=cand.hr_override_status,
                hr_notes=cand.hr_notes,
                reviewed_at=cand.reviewed_at,
                reviewed_by_id=cand.reviewed_by_id,
                candidate_name=cand_name,
                candidate_email=cand_email,
                candidate_phone=cand_phone,
                years_of_experience=years_exp,
                matched_skills=matched_skills,
                missing_skills=missing_skills,
                has_ml_work=has_ml,
                model_used=model_used,
                created_at=cand.created_at,
                error_message=cand.error_message,
            )
        )

    if sort_by == "score":
        if order == "desc":
            items.sort(
                key=lambda x: (
                    -float(x.score) if x.score is not None else float("inf"),
                    -float(len(x.matched_skills or [])),
                    -(float(x.years_of_experience) if isinstance(x.years_of_experience, (int, float)) else 0.0),
                    (x.candidate_name or x.filename).lower(),
                )
            )
        else:
            items.sort(
                key=lambda x: (
                    float(x.score) if x.score is not None else float("inf"),
                    float(len(x.matched_skills or [])),
                    (float(x.years_of_experience) if isinstance(x.years_of_experience, (int, float)) else 0.0),
                    (x.candidate_name or x.filename).lower(),
                )
            )
    elif sort_by == "name":
        items.sort(
            key=lambda x: (x.candidate_name or x.filename).lower(),
            reverse=(order == "desc"),
        )

    return items


def _sync_candidate_canonical_recommendation(candidate: Candidate, db: Session) -> None:
    """Guarantee canonical recommendation synchronization with candidate score."""
    if candidate.score is not None:
        canonical_rec = score_to_recommendation(candidate.score)
        changed = False
        if candidate.recommendation != canonical_rec:
            candidate.recommendation = canonical_rec
            changed = True
        if candidate.result_json:
            rj = dict(candidate.result_json)
            if rj.get("recommendation") != canonical_rec:
                rj["recommendation"] = canonical_rec
                changed = True
            if "score_breakdown" in rj and isinstance(rj["score_breakdown"], dict):
                sb = dict(rj["score_breakdown"])
                if sb.get("recommendation") != canonical_rec:
                    sb["recommendation"] = canonical_rec
                    rj["score_breakdown"] = sb
                    changed = True
            if changed:
                candidate.result_json = rj
        if changed:
            db.commit()
            db.refresh(candidate)


# ── Compare Candidates ─────────────────────────────────────────────────────

@router.get(
    "/candidates/compare",
    response_model=List[CandidateDetailResponse],
    summary="Compare 2 to 3 candidates from the same job",
)
def compare_candidates(
    request: Request,
    ids: List[str] = Query(..., description="Candidate IDs to compare (e.g. ?ids=1&ids=2 or ?ids=1,2)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[CandidateDetailResponse]:
    """Retrieve full details for 2 or 3 candidates belonging to the same job."""
    parsed_ids: List[int] = []
    for item in ids:
        for part in str(item).split(","):
            part = part.strip()
            if not part:
                continue
            try:
                parsed_ids.append(int(part))
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid candidate ID: {part}",
                )

    if len(parsed_ids) < 2 or len(parsed_ids) > 3:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Comparison requires between 2 and 3 candidates",
        )

    if len(set(parsed_ids)) != len(parsed_ids):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Duplicate candidate IDs provided",
        )

    # Fetch candidates belonging to the current user
    candidates = db.scalars(
        select(Candidate)
        .join(Job, Candidate.job_id == Job.id)
        .where(Candidate.id.in_(parsed_ids), Job.user_id == current_user.id)
    ).all()

    if len(candidates) != len(parsed_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found or access denied",
        )

    # Validate same-job rule
    job_ids = {c.job_id for c in candidates}
    if len(job_ids) != 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="All candidates compared must belong to the same job",
        )

    cand_by_id = {c.id: c for c in candidates}
    results: List[CandidateDetailResponse] = []
    for cid in parsed_ids:
        c = cand_by_id[cid]
        _sync_candidate_canonical_recommendation(c, db)
        item = CandidateDetailResponse.model_validate(c)
        if c.job:
            item.job_title = c.job.title
        results.append(item)

    return results


# ── Candidate Details ───────────────────────────────────────────────────────

@router.get(
    "/candidates/{candidate_id}",
    response_model=CandidateDetailResponse,
    summary="Get full candidate screening details",
)
def get_candidate_detail(
    candidate_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateDetailResponse:
    """Retrieve full screening analysis and structured breakdown for a candidate."""
    candidate = db.scalar(
        select(Candidate)
        .join(Job, Candidate.job_id == Job.id)
        .where(Candidate.id == candidate_id, Job.user_id == current_user.id)
    )
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found or access denied",
        )

    _sync_candidate_canonical_recommendation(candidate, db)

    res = CandidateDetailResponse.model_validate(candidate)
    if candidate.job:
        res.job_title = candidate.job.title
    return res


# ── Review Candidate (HR Override) ──────────────────────────────────────────

@router.patch(
    "/candidates/{candidate_id}/review",
    response_model=CandidateDetailResponse,
    summary="Submit HR override status and notes for a candidate",
)
def review_candidate(
    candidate_id: int,
    payload: CandidateReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateDetailResponse:
    """Allow HR to override candidate recommendation and add reviewer notes.

    AI recommendation is preserved without modification.
    """
    candidate = db.scalar(
        select(Candidate)
        .join(Job, Candidate.job_id == Job.id)
        .where(Candidate.id == candidate_id, Job.user_id == current_user.id)
    )
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found or access denied",
        )

    if "hr_override_status" in payload.model_fields_set:
        status_val = payload.hr_override_status.strip() if payload.hr_override_status else None
        if status_val and status_val not in ("Shortlist", "Maybe", "Reject"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid override status. Must be Shortlist, Maybe, Reject, or empty to clear.",
            )
        candidate.hr_override_status = status_val

    if "hr_notes" in payload.model_fields_set:
        candidate.hr_notes = sanitize_text(payload.hr_notes.strip()) if payload.hr_notes else None

    candidate.reviewed_by_id = current_user.id
    candidate.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(candidate)

    return CandidateDetailResponse.model_validate(candidate)


# ── Re-analyze Candidate ────────────────────────────────────────────────────

@router.post(
    "/candidates/{candidate_id}/reanalyze",
    response_model=CandidateDetailResponse,
    summary="Re-analyze a candidate against their job requirements",
)
@limiter.limit("10/minute")
async def reanalyze_candidate(
    request: Request,
    candidate_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateDetailResponse:
    """Re-screen an existing candidate with Gemini AI and re-calculate deterministic scores."""
    candidate = db.scalar(
        select(Candidate)
        .join(Job, Candidate.job_id == Job.id)
        .where(Candidate.id == candidate_id, Job.user_id == current_user.id)
    )
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found or access denied",
        )

    job = candidate.job

    if not candidate.extracted_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No extracted text available for re-analysis. Please re-upload the resume file.",
        )

    try:
        ai_output, model_used = await score_candidate(
            cv_text=candidate.extracted_text,
            job_title=job.title,
            job_description=job.description,
            required_skills=job.required_skills,
            required_experience_years=job.required_experience_years,
        )
    except (GeminiQuotaError, GeminiServiceError) as gemini_err:
        candidate.status = "failed"
        err_str = str(gemini_err)
        is_quota = (
            isinstance(gemini_err, GeminiQuotaError)
            or "429" in err_str
            or "quota" in err_str.lower()
            or "limit" in err_str.lower()
            or "resource_exhausted" in err_str.lower()
        )
        if is_quota:
            err_str = "AI daily limit reached, try again later or use Retry"
        candidate.error_message = err_str
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS if is_quota else status.HTTP_502_BAD_GATEWAY,
            detail=err_str,
        )

    candidate_skills = ai_output.get("skills_found", [])
    candidate_years = ai_output.get("years_of_experience")
    raw_ai_score = ai_output.get("match_score", 0.0)
    sub_scores = ai_output.get("sub_scores")
    has_ml = ai_output.get("has_ml_work", False)

    breakdown = compute_deterministic_score(
        required_skills=job.required_skills,
        required_experience_years=job.required_experience_years,
        candidate_skills=candidate_skills,
        candidate_years=candidate_years,
        gemini_match_score=raw_ai_score,
        sub_scores=sub_scores,
        has_ml_work=has_ml,
        job_title=job.title,
        job_description=job.description,
    )

    final_result_payload = sanitize_data({
        **ai_output,
        "job_version": job.version,
        "model_used": model_used,
        "text_truncated": False,
        "score_breakdown": breakdown.model_dump(),
    })

    candidate.status = "completed"
    candidate.error_message = None
    candidate.result_json = final_result_payload
    candidate.score = float(breakdown.final_score)
    candidate.recommendation = sanitize_text(breakdown.recommendation)

    db.commit()
    db.refresh(candidate)

    return CandidateDetailResponse.model_validate(candidate)


# ── Delete Candidate ────────────────────────────────────────────────────────

@router.delete(
    "/candidates/{candidate_id}",
    response_model=MessageResponse,
    summary="Delete a candidate record",
)
def delete_candidate(
    candidate_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MessageResponse:
    """Delete a candidate CV record and associated screening results."""
    candidate = db.scalar(
        select(Candidate)
        .join(Job, Candidate.job_id == Job.id)
        .where(Candidate.id == candidate_id, Job.user_id == current_user.id)
    )
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found or access denied",
        )

    db.delete(candidate)
    db.commit()
    return MessageResponse(message="Candidate deleted successfully")
