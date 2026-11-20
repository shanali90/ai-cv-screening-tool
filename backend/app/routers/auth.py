"""Auth router — registration, login, logout, and current-user retrieval."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models import User
from app.schemas import (
    LoginRequest,
    MessageResponse,
    UserCreate,
    UserResponse,
)
from app.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

def get_client_ip(request: Request) -> str:
    """Extract real client IP taking into account reverse proxy headers."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return get_remote_address(request)


limiter = Limiter(key_func=get_client_ip)
router = APIRouter()


@router.post("/register", response_model=UserResponse, status_code=201)
def register(
    body: UserCreate,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    """Create a new user account.
    
    Registration is allowed for the very first user, or if ALLOW_REGISTRATION is True.
    Otherwise returns 403.
    """
    existing = db.query(User).filter(User.email == body.email).first()
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail={"error": {"code": "EMAIL_EXISTS", "message": "Email already registered"}},
        )

    user_count = db.query(User).count()
    if user_count > 0 and not settings.ALLOW_REGISTRATION:
        raise HTTPException(
            status_code=403,
            detail={"error": {"code": "REGISTRATION_DISABLED", "message": "Registration is disabled"}},
        )

    user = User(email=body.email, password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=UserResponse)
@limiter.limit("5/minute")
def login(
    request: Request,
    body: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    """Authenticate and set an HTTP-only JWT cookie."""
    user = db.query(User).filter(User.email == body.email).first()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(
            status_code=401,
            detail={"error": {"code": "INVALID_CREDENTIALS", "message": "Invalid email or password"}},
        )

    token = create_access_token(user.id, settings)
    hostname = request.url.hostname or "localhost"
    is_localhost = hostname in ("localhost", "127.0.0.1", "testserver")
    is_https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    is_secure = is_https or not is_localhost

    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=is_secure,
        max_age=settings.JWT_EXPIRY_HOURS * 3600,
        path="/",
    )
    return user


@router.post("/logout", response_model=MessageResponse)
def logout(response: Response) -> dict[str, str]:
    """Clear the JWT cookie."""
    response.delete_cookie(key="access_token", path="/")
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)) -> User:
    """Return the currently authenticated user."""
    return current_user
