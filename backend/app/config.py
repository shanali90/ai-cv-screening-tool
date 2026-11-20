"""Application configuration settings."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_DIR = Path(__file__).resolve().parent.parent.parent
_BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment or .env file."""

    model_config = SettingsConfigDict(
        env_file=[
            str(_ROOT_DIR / ".env"),
            str(_BACKEND_DIR / ".env"),
            ".env",
        ],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    PORT: int = 8000
    DATABASE_URL: str = "sqlite:///./cvscreener.db"
    JWT_SECRET: str = ""
    JWT_EXPIRY_HOURS: int = 8
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3-flash-preview"
    GEMINI_FALLBACK_MODEL: str = "gemini-3.1-flash-lite"
    ALLOW_REGISTRATION: bool = False
    APP_BASE_URL: str = ""
    DEMO_MODE: bool = False
    MAX_FILE_SIZE_MB: int = 5
    MAX_FILES_PER_REQUEST: int = 20
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000"

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        if self.APP_BASE_URL:
            base = self.APP_BASE_URL.strip().rstrip("/")
            if base and base not in origins:
                origins.append(base)
        return origins


DISALLOWED_JWT_SECRETS = {
    "",
    "change-this-to-a-long-random-string",
    "dev-secret-key-change-in-production-long-random-string",
    "your-jwt-secret-here",
    "placeholder",
    "secret",
}


def validate_jwt_secret(secret: str) -> None:
    """Validate that JWT_SECRET is not missing or a known insecure placeholder."""
    val = (secret or "").strip()
    if not val or val in DISALLOWED_JWT_SECRETS or len(val) < 16:
        raise ValueError(
            "FATAL: Insecure or placeholder JWT_SECRET detected. "
            "Please configure a strong random secret in your .env file."
        )

    # Scoring Weights (Total 100%)
    WEIGHT_SKILLS: float = 0.40
    WEIGHT_EXPERIENCE: float = 0.25
    WEIGHT_EDUCATION: float = 0.10
    WEIGHT_OVERALL: float = 0.15
    WEIGHT_ML_PROJECT: float = 0.10

    # Recommendation Thresholds
    SCORE_THRESHOLD_SHORTLIST: int = 75
    SCORE_THRESHOLD_MAYBE: int = 50

    # Recommendation Labels
    RECOMMENDATION_SHORTLIST: str = "Shortlist"
    RECOMMENDATION_MAYBE: str = "Maybe"
    RECOMMENDATION_REJECT: str = "Reject"


# Module-level exported constants for convenient access
WEIGHT_SKILLS = 0.40
WEIGHT_EXPERIENCE = 0.25
WEIGHT_EDUCATION = 0.10
WEIGHT_OVERALL = 0.15
WEIGHT_ML_PROJECT = 0.10

SCORE_THRESHOLD_SHORTLIST = 75
SCORE_THRESHOLD_MAYBE = 50

RECOMMENDATION_SHORTLIST = "Shortlist"
RECOMMENDATION_MAYBE = "Maybe"
RECOMMENDATION_REJECT = "Reject"


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
