"""Dashboard summary endpoint for aggregated metrics, attention items, and recent activity."""

from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Candidate, Job, User
from app.routers.auth import get_current_user
from app.schemas import (
    AttentionItem,
    DashboardJobItem,
    DashboardKpiStats,
    DashboardSummaryResponse,
    JobVerdictCounts,
    OnboardingStats,
    RecentActivityItem,
)

router = APIRouter()


@router.get(
    "/summary",
    response_model=DashboardSummaryResponse,
    summary="Get aggregated dashboard summary for the current user",
)
def get_dashboard_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DashboardSummaryResponse:
    """Return attention items, per-job verdict distributions, recent activity,

    and onboarding status in a single fast, user-isolated query.
    No server-side caching: updates immediately when data changes.
    """
    # 1. Fetch all jobs belonging to the current user with their candidates
    jobs = db.scalars(
        select(Job)
        .where(Job.user_id == current_user.id)
        .options(joinedload(Job.candidates))
        .order_by(Job.created_at.desc())
    ).unique().all()

    total_jobs = len(jobs)
    total_candidates = 0
    has_reviews = False

    screened_cvs = 0
    shortlisted_kpi = 0
    pending_review_kpi = 0

    attention_items: list[AttentionItem] = []
    dashboard_jobs: list[DashboardJobItem] = []
    all_activities: list[RecentActivityItem] = []

    for job in jobs:
        cands = job.candidates or []
        job_total = len(cands)
        total_candidates += job_total

        shortlist_count = 0
        maybe_count = 0
        reject_count = 0
        latest_job_activity = job.created_at

        for cand in cands:
            effective_verdict = cand.hr_override_status or cand.recommendation

            # Track reviews
            if cand.hr_override_status or cand.hr_notes:
                has_reviews = True

            # Track verdict distribution
            if effective_verdict == "Shortlist":
                shortlist_count += 1
            elif effective_verdict == "Maybe":
                maybe_count += 1
            elif effective_verdict == "Reject":
                reject_count += 1

            # Track KPI strip counters
            if cand.status == "completed":
                screened_cvs += 1
                if effective_verdict == "Shortlist":
                    shortlisted_kpi += 1
                elif (
                    effective_verdict == "Maybe"
                    and not cand.hr_override_status
                    and not cand.hr_notes
                ):
                    pending_review_kpi += 1
            elif cand.status == "failed":
                pending_review_kpi += 1

            # Activity timestamp tracking
            cand_time = cand.reviewed_at or cand.created_at
            if cand_time and (latest_job_activity is None or cand_time > latest_job_activity):
                latest_job_activity = cand_time

            # Check Attention Criteria
            cand_name = (
                (cand.result_json.get("candidate_name") if cand.result_json else None)
                or cand.filename
            )

            if cand.status == "failed":
                attention_items.append(
                    AttentionItem(
                        id=cand.id,
                        candidate_id=cand.id,
                        job_id=job.id,
                        job_title=job.title,
                        candidate_name=cand_name,
                        filename=cand.filename,
                        status="failed",
                        type="failed",
                        error_message=cand.error_message or "Screening encountered an error",
                        created_at=cand.created_at,
                        score=cand.score,
                        recommendation=cand.recommendation,
                    )
                )
            elif cand.status == "processing":
                attention_items.append(
                    AttentionItem(
                        id=cand.id,
                        candidate_id=cand.id,
                        job_id=job.id,
                        job_title=job.title,
                        candidate_name=cand_name,
                        filename=cand.filename,
                        status="processing",
                        type="processing",
                        error_message=None,
                        created_at=cand.created_at,
                        score=cand.score,
                        recommendation=cand.recommendation,
                    )
                )
            elif (
                cand.status == "completed"
                and effective_verdict == "Maybe"
                and not cand.hr_override_status
                and not cand.hr_notes
            ):
                attention_items.append(
                    AttentionItem(
                        id=cand.id,
                        candidate_id=cand.id,
                        job_id=job.id,
                        job_title=job.title,
                        candidate_name=cand_name,
                        filename=cand.filename,
                        status="completed",
                        type="maybe_unreviewed",
                        error_message=None,
                        created_at=cand.created_at,
                        score=cand.score,
                        recommendation="Maybe",
                    )
                )

            # Record event in activity log
            if cand.reviewed_at and (cand.hr_override_status or cand.hr_notes):
                all_activities.append(
                    RecentActivityItem(
                        id=f"act_rev_{cand.id}_{int(cand.reviewed_at.timestamp())}",
                        type="reviewed",
                        candidate_id=cand.id,
                        candidate_name=cand_name,
                        job_id=job.id,
                        job_title=job.title,
                        timestamp=cand.reviewed_at,
                        verdict=effective_verdict,
                        score=cand.score,
                        details=f"HR review saved: {cand.hr_override_status or 'Notes added'}",
                    )
                )
            elif cand.status == "completed":
                all_activities.append(
                    RecentActivityItem(
                        id=f"act_screen_{cand.id}_{int(cand.created_at.timestamp())}",
                        type="screened",
                        candidate_id=cand.id,
                        candidate_name=cand_name,
                        job_id=job.id,
                        job_title=job.title,
                        timestamp=cand.created_at,
                        verdict=effective_verdict,
                        score=cand.score,
                        details=f"Screened: {effective_verdict or 'Completed'} ({cand.score or 0:.0f}/100)",
                    )
                )
            elif cand.status == "failed":
                all_activities.append(
                    RecentActivityItem(
                        id=f"act_fail_{cand.id}_{int(cand.created_at.timestamp())}",
                        type="failed",
                        candidate_id=cand.id,
                        candidate_name=cand_name,
                        job_id=job.id,
                        job_title=job.title,
                        timestamp=cand.created_at,
                        verdict="Failed",
                        score=None,
                        details=cand.error_message or "Screening failed",
                    )
                )

        dashboard_jobs.append(
            DashboardJobItem(
                id=job.id,
                title=job.title,
                candidate_count=job_total,
                verdict_counts=JobVerdictCounts(
                    shortlist=shortlist_count,
                    maybe=maybe_count,
                    reject=reject_count,
                    total=job_total,
                ),
                last_activity_at=latest_job_activity,
                created_at=job.created_at,
            )
        )

    # Sort attention items: failed first, then processing, then maybe_unreviewed
    type_priority = {"failed": 0, "processing": 1, "maybe_unreviewed": 2}
    attention_items.sort(
        key=lambda item: (type_priority.get(item.type, 9), -item.created_at.timestamp())
    )

    # Sort recent activity: most recent first, limit to 8
    all_activities.sort(key=lambda a: a.timestamp, reverse=True)
    recent_8 = all_activities[:8]

    # Sort jobs by last activity descending
    dashboard_jobs.sort(
        key=lambda j: j.last_activity_at.timestamp() if j.last_activity_at else 0.0,
        reverse=True,
    )

    return DashboardSummaryResponse(
        total_jobs=total_jobs,
        total_candidates=total_candidates,
        kpi_stats=DashboardKpiStats(
            active_jobs=total_jobs,
            screened_cvs=screened_cvs,
            shortlisted=shortlisted_kpi,
            pending_review=pending_review_kpi,
        ),
        attention_items=attention_items[:20],
        jobs=dashboard_jobs,
        recent_activity=recent_8,
        onboarding=OnboardingStats(
            has_jobs=total_jobs > 0,
            has_candidates=total_candidates > 0,
            has_reviews=has_reviews,
        ),
    )
