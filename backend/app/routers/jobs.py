"""Jobs router — CRUD for job postings."""

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Candidate, Job, User
from app.schemas import JobCreate, JobResponse, JobUpdate
from app.security import get_current_user

router = APIRouter()


def _job_to_response(job: Job, db: Session) -> dict:
    """Convert a Job ORM instance to a dict compatible with JobResponse."""
    candidates = db.query(Candidate).filter(Candidate.job_id == job.id).all()
    count = len(candidates)
    shortlist_count = sum(1 for c in candidates if (c.hr_override_status or c.recommendation) == "Shortlist")
    maybe_count = sum(1 for c in candidates if (c.hr_override_status or c.recommendation) == "Maybe")
    reject_count = sum(1 for c in candidates if (c.hr_override_status or c.recommendation) == "Reject")
    return {
        "id": job.id,
        "user_id": job.user_id,
        "title": job.title,
        "description": job.description,
        "required_skills": job.required_skills,
        "required_experience_years": job.required_experience_years,
        "version": job.version,
        "created_at": job.created_at,
        "candidate_count": count,
        "shortlist_count": shortlist_count,
        "maybe_count": maybe_count,
        "reject_count": reject_count,
    }


@router.post("", response_model=JobResponse, status_code=201)
@router.post("/", response_model=JobResponse, status_code=201, include_in_schema=False)
def create_job(
    body: JobCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Create a new job posting."""
    job = Job(
        user_id=current_user.id,
        title=body.title,
        description=body.description,
        required_skills=body.required_skills,
        required_experience_years=body.required_experience_years,
        version=1,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return _job_to_response(job, db)


@router.get("", response_model=list[JobResponse])
@router.get("/", response_model=list[JobResponse], include_in_schema=False)
def list_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    """List all jobs belonging to the current user."""
    jobs = (
        db.query(Job)
        .filter(Job.user_id == current_user.id)
        .order_by(Job.created_at.desc())
        .all()
    )
    return [_job_to_response(j, db) for j in jobs]


@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Retrieve a single job by ID."""
    job = db.query(Job).filter(Job.id == job_id, Job.user_id == current_user.id).first()
    if job is None:
        raise HTTPException(
            status_code=404,
            detail={"error": {"code": "NOT_FOUND", "message": "Job not found"}},
        )
    return _job_to_response(job, db)


@router.put("/{job_id}", response_model=JobResponse)
def update_job(
    job_id: int,
    body: JobUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Update an existing job posting."""
    job = db.query(Job).filter(Job.id == job_id, Job.user_id == current_user.id).first()
    if job is None:
        raise HTTPException(
            status_code=404,
            detail={"error": {"code": "NOT_FOUND", "message": "Job not found"}},
        )

    update_data = body.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(
            status_code=400,
            detail={"error": {"code": "BAD_REQUEST", "message": "No fields to update"}},
        )

    version_fields = {"required_skills", "required_experience_years", "description"}
    should_bump_version = False

    for field, value in update_data.items():
        if field in version_fields and getattr(job, field) != value:
            should_bump_version = True
        setattr(job, field, value)

    if should_bump_version:
        job.version += 1

    db.commit()
    db.refresh(job)
    return _job_to_response(job, db)


@router.delete("/{job_id}", status_code=204)
def delete_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Delete a job and all its candidates."""
    job = db.query(Job).filter(Job.id == job_id, Job.user_id == current_user.id).first()
    if job is None:
        raise HTTPException(
            status_code=404,
            detail={"error": {"code": "NOT_FOUND", "message": "Job not found"}},
        )

    db.query(Candidate).filter(Candidate.job_id == job.id).delete()
    db.delete(job)
    db.commit()
    return Response(status_code=204)
