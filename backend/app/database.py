"""Database setup and session management."""

from collections.abc import Generator
import logging
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()

db_url = (settings.DATABASE_URL or "").strip()

# 1. Normalize Postgres URLs for SQLAlchemy 2.0 + psycopg 3
if db_url.startswith("postgres://"):
    db_url = "postgresql+psycopg://" + db_url[len("postgres://"):]
elif db_url.startswith("postgresql://") and not db_url.startswith("postgresql+psycopg://"):
    db_url = "postgresql+psycopg://" + db_url[len("postgresql://"):]

# 2. Ensure Neon SSL requirements are satisfied for Postgres
if "postgresql" in db_url and "sslmode=" not in db_url:
    separator = "&" if "?" in db_url else "?"
    db_url = f"{db_url}{separator}sslmode=require"

# 3. Resolve relative SQLite paths safely
if db_url.startswith("sqlite:///") and not db_url.startswith("sqlite:////") and not db_url.startswith("sqlite:///:memory:"):
    rel_path = db_url[len("sqlite:///"):]
    if rel_path.startswith("./"):
        rel_path = rel_path[2:]
    backend_dir = Path(__file__).resolve().parent.parent
    abs_db_path = (backend_dir / rel_path).resolve()
    db_url = f"sqlite:///{abs_db_path.as_posix()}"

engine_kwargs: dict = {}
if "sqlite" in db_url:
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    # Postgres / Neon serverless optimizations:
    # pool_pre_ping prevents dead socket errors when Neon serverless compute sleeps after 5m of inactivity
    # pool_recycle recycles connections before timeouts
    engine_kwargs["pool_pre_ping"] = True
    engine_kwargs["pool_recycle"] = 300

engine = create_engine(db_url, **engine_kwargs)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Base declarative class for SQLAlchemy models."""
    pass


def get_db() -> Generator[Session, None, None]:
    """Dependency that yields a database session and closes it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def migrate_candidate_recommendations(session: Session) -> int:
    """Safe startup migration: recompute recommendation from stored score for all candidates.

    Guarantees legacy rows and result_json match canonical thresholds:
    - >= 75: Shortlist
    - 50 - 74: Maybe
    - < 50: Reject
    """
    from app.models import Candidate
    from app.services.scoring import score_to_recommendation

    candidates = session.query(Candidate).all()
    updated_count = 0

    for cand in candidates:
        if cand.score is not None:
            expected_rec = score_to_recommendation(cand.score)
            changed = False
            if cand.recommendation != expected_rec:
                cand.recommendation = expected_rec
                changed = True

            if cand.result_json:
                rj = dict(cand.result_json)
                if rj.get("recommendation") != expected_rec:
                    rj["recommendation"] = expected_rec
                    changed = True
                if "score_breakdown" in rj and isinstance(rj["score_breakdown"], dict):
                    sb = dict(rj["score_breakdown"])
                    if sb.get("recommendation") != expected_rec:
                        sb["recommendation"] = expected_rec
                        rj["score_breakdown"] = sb
                        changed = True
                if changed:
                    cand.result_json = rj

            if changed:
                updated_count += 1

    if updated_count > 0:
        session.commit()
    return updated_count


def migrate_schema_columns() -> None:
    """Ensure optional columns added in later phases exist on sqlite tables."""
    if engine.dialect.name != "sqlite":
        return

    from sqlalchemy import text
    with engine.connect() as conn:
        cols = [r[1] for r in conn.execute(text("PRAGMA table_info(candidates)")).fetchall()]
        if cols:
            if "hr_override_status" not in cols:
                conn.execute(text("ALTER TABLE candidates ADD COLUMN hr_override_status VARCHAR"))
            if "hr_notes" not in cols:
                conn.execute(text("ALTER TABLE candidates ADD COLUMN hr_notes TEXT"))
            if "reviewed_by_id" not in cols:
                conn.execute(text("ALTER TABLE candidates ADD COLUMN reviewed_by_id INTEGER REFERENCES users(id)"))
            if "reviewed_at" not in cols:
                conn.execute(text("ALTER TABLE candidates ADD COLUMN reviewed_at TIMESTAMP"))
            conn.commit()


def recover_stale_processing_candidates(session: Session) -> int:
    """Recover candidates stuck in 'processing' status on server startup."""
    from app.models import Candidate

    stale_candidates = session.query(Candidate).filter(Candidate.status == "processing").all()
    for c in stale_candidates:
        c.status = "failed"
        c.error_message = "Server restarted during processing"
    if stale_candidates:
        session.commit()
    return len(stale_candidates)


def check_and_seed_demo_data(session: Session) -> None:
    """If DEMO_MODE is true and no jobs exist, auto-seed demo jobs and candidates."""
    current_settings = get_settings()
    if not current_settings.DEMO_MODE:
        return

    from app.models import Job, User
    from app.security import hash_password
    from app.services.demo_seeder import seed_demo_records

    # Check if any jobs exist
    job_count = session.query(Job).count()
    if job_count > 0:
        logger.info("DEMO_MODE is active: jobs already present (%d), skipping auto-seed.", job_count)
        return

    # Find or create a demo user
    user = session.query(User).first()
    if not user:
        import secrets
        # Demo user credentials
        demo_email = "demo@techwave.com"
        demo_pwd = secrets.token_urlsafe(16)
        user = User(email=demo_email, password_hash=hash_password(demo_pwd))
        session.add(user)
        session.commit()
        session.refresh(user)
        logger.info("DEMO_MODE: Created default demo account: %s", demo_email)

    result = seed_demo_records(session, user)
    logger.info("DEMO_MODE: Seeded %d jobs and %d candidates for user %s", result["jobs"], result["candidates"], user.email)


def init_db() -> None:
    """Create all tables defined on Base metadata and run migrations."""
    Base.metadata.create_all(bind=engine)
    migrate_schema_columns()
    with SessionLocal() as session:
        migrate_candidate_recommendations(session)
        recover_stale_processing_candidates(session)
        check_and_seed_demo_data(session)
