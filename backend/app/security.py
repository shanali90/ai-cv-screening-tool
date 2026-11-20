"""Authentication utilities — password hashing and JWT handling."""

from datetime import UTC, datetime, timedelta
import bcrypt
from fastapi import Depends, HTTPException, Request
import jwt
from jwt.exceptions import PyJWTError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models import User

ALGORITHM = "HS256"


# ── Password helpers (Direct bcrypt, no passlib) ───────────────────────────

def hash_password(password: str) -> str:
    """Return a bcrypt hash of *password*."""
    pwd_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pwd_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Check *plain_password* against *hashed_password* using direct bcrypt."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except Exception:
        return False


# ── JWT helpers ─────────────────────────────────────────────────────────────

def create_access_token(user_id: int, settings: Settings) -> str:
    """Create a signed JWT for *user_id*."""
    payload = {
        "sub": str(user_id),
        "exp": datetime.now(UTC) + timedelta(hours=settings.JWT_EXPIRY_HOURS),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=ALGORITHM)


# ── FastAPI dependency ──────────────────────────────────────────────────────

def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    """Extract and validate the JWT from the ``access_token`` cookie.

    Returns the authenticated :class:`User` or raises ``HTTPException(401)``.
    """
    token: str | None = request.cookies.get("access_token")
    if token is None:
        raise HTTPException(
            status_code=401,
            detail={"error": {"code": "UNAUTHORIZED", "message": "Not authenticated"}},
        )

    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[ALGORITHM],
        )
        user_id_str: str | None = payload.get("sub")
        if user_id_str is None:
            raise PyJWTError("Missing subject claim")
        user_id = int(user_id_str)
    except (PyJWTError, ValueError):
        raise HTTPException(
            status_code=401,
            detail={"error": {"code": "UNAUTHORIZED", "message": "Not authenticated"}},
        )

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(
            status_code=401,
            detail={"error": {"code": "UNAUTHORIZED", "message": "Not authenticated"}},
        )

    return user
