"""Pydantic v2 request / response schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ── Auth ────────────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    created_at: datetime


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


# ── Jobs ────────────────────────────────────────────────────────────────────

class JobCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1)
    required_skills: list[str] = Field(min_length=1)
    required_experience_years: int = Field(ge=0, le=50)


class JobUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, min_length=1)
    required_skills: Optional[list[str]] = Field(default=None, min_length=1)
    required_experience_years: Optional[int] = Field(default=None, ge=0, le=50)


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    title: str
    description: str
    required_skills: list[str]
    required_experience_years: int
    version: int
    created_at: datetime
    candidate_count: int = 0
    shortlist_count: int = 0
    maybe_count: int = 0
    reject_count: int = 0


# ── Generic ─────────────────────────────────────────────────────────────────

class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


class MessageResponse(BaseModel):
    message: str


# ── Candidates ──────────────────────────────────────────────────────────────

class CandidateListItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    job_title: Optional[str] = None
    filename: str
    status: str
    score: Optional[float] = None
    recommendation: Optional[str] = None
    hr_override_status: Optional[str] = None
    hr_notes: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    reviewed_by_id: Optional[int] = None
    candidate_name: Optional[str] = None
    candidate_email: Optional[str] = None
    candidate_phone: Optional[str] = None
    years_of_experience: Optional[float] = None
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    has_ml_work: bool = False
    model_used: Optional[str] = None
    created_at: datetime
    error_message: Optional[str] = None


class CandidateDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    job_title: Optional[str] = None
    filename: str
    file_hash: str
    status: str
    score: Optional[float] = None
    recommendation: Optional[str] = None
    extracted_text: Optional[str] = None
    error_message: Optional[str] = None
    result_json: Optional[dict] = None
    hr_override_status: Optional[str] = None
    hr_notes: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    reviewed_by_id: Optional[int] = None
    created_at: datetime


class CandidateReviewRequest(BaseModel):
    hr_override_status: Optional[str] = Field(
        default=None,
        description="Override status: 'Shortlist', 'Maybe', 'Reject', or null/empty to clear override",
    )
    hr_notes: Optional[str] = None


class JobCandidateStats(BaseModel):
    total: int
    shortlist_count: int
    maybe_count: int
    reject_count: int
    avg_score: float
    score_histogram: list[int]  # 10 bins: 0-9, 10-19, ..., 90-100


class PaginatedCandidateListResponse(BaseModel):
    items: list[CandidateListItemResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
    stats: JobCandidateStats


class CandidateUploadResult(BaseModel):
    filename: str
    status: str  # "completed", "failed", "cached"
    candidate_id: Optional[int] = None
    score: Optional[float] = None
    recommendation: Optional[str] = None
    error: Optional[str] = None


class BatchUploadResponse(BaseModel):
    total_files: int
    processed: int
    failed: int
    cached: int
    candidates: list[CandidateUploadResult]


# ── AI Health ───────────────────────────────────────────────────────────────

class AiHealthResponse(BaseModel):
    status: str
    model: str
    fallback_model: str
    active_model: Optional[str] = None
    latency_ms: Optional[float] = None
    response: Optional[str] = None
    warning: Optional[str] = None
    error: Optional[str] = None
    cached: bool = False
    message: Optional[str] = None
    rate_limited: bool = False


# ── Dashboard Summary ─────────────────────────────────────────────────────────

class AttentionItem(BaseModel):
    id: int
    candidate_id: int
    job_id: int
    job_title: str
    candidate_name: str
    filename: str
    status: str
    type: str  # "failed" | "processing" | "maybe_unreviewed"
    error_message: Optional[str] = None
    created_at: datetime
    score: Optional[float] = None
    recommendation: Optional[str] = None


class JobVerdictCounts(BaseModel):
    shortlist: int = 0
    maybe: int = 0
    reject: int = 0
    total: int = 0


class DashboardJobItem(BaseModel):
    id: int
    title: str
    candidate_count: int
    verdict_counts: JobVerdictCounts
    last_activity_at: Optional[datetime] = None
    created_at: datetime


class RecentActivityItem(BaseModel):
    id: str
    type: str  # "screened" | "reviewed" | "failed"
    candidate_id: int
    candidate_name: str
    job_id: int
    job_title: str
    timestamp: datetime
    verdict: Optional[str] = None
    score: Optional[float] = None
    details: Optional[str] = None


class OnboardingStats(BaseModel):
    has_jobs: bool
    has_candidates: bool
    has_reviews: bool
    has_exports: bool = False


class DashboardKpiStats(BaseModel):
    active_jobs: int = 0
    screened_cvs: int = 0
    shortlisted: int = 0
    pending_review: int = 0


class DashboardSummaryResponse(BaseModel):
    total_jobs: int
    total_candidates: int
    kpi_stats: DashboardKpiStats = Field(default_factory=DashboardKpiStats)
    attention_items: list[AttentionItem]
    jobs: list[DashboardJobItem]
    recent_activity: list[RecentActivityItem]
    onboarding: OnboardingStats

