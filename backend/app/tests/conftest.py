import os
import sys

# 1. Force strictly isolated SQLite in-memory database and test credentials
# MUST be set before any app modules are imported
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["GEMINI_API_KEY"] = "mock-test-key-for-isolated-tests"
os.environ["JWT_SECRET"] = "test-secret-key-12345-at-least-32-bytes-long-for-pyjwt"
os.environ["ALLOW_REGISTRATION"] = "true"
os.environ["DEMO_MODE"] = "false"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from unittest.mock import MagicMock, AsyncMock, patch

from app.config import Settings, get_settings
# Re-clear settings cache to guarantee in-memory SQLite URL is loaded
get_settings.cache_clear()

import app.database as app_db
from app.database import Base, get_db
from app.main import app
from app.routers.auth import limiter as auth_limiter

# In-memory SQLite for tests
TEST_ENGINE = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=TEST_ENGINE)

# Rebind database module references to isolated SQLite
app_db.engine = TEST_ENGINE
app_db.SessionLocal = TestingSession


def pytest_sessionstart(session):
    """Guard: abort test run immediately if the configured engine is not SQLite."""
    from app.database import engine
    if engine.dialect.name != "sqlite":
        pytest.exit(
            f"CRITICAL TEST ISOLATION FAILURE: pytest must strictly run against SQLite! "
            f"Configured engine dialect is '{engine.dialect.name}' ({engine.url}). "
            f"Aborting test run immediately to protect external databases.",
            returncode=1,
        )


def override_get_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def setup_db():
    """Create tables before each test, drop after."""
    Base.metadata.create_all(bind=TEST_ENGINE)
    yield
    Base.metadata.drop_all(bind=TEST_ENGINE)


@pytest.fixture
def client():
    """Test client with overridden DB."""
    app.dependency_overrides[get_db] = override_get_db
    app.state.limiter.enabled = False
    auth_limiter.enabled = False
    test_settings = Settings(
        DATABASE_URL="sqlite:///:memory:",
        JWT_SECRET="test-secret-key-12345-at-least-32-bytes-long-for-pyjwt",
        ALLOW_REGISTRATION=True,
        GEMINI_API_KEY="test-mock-gemini-key",
    )
    app.dependency_overrides[get_settings] = lambda: test_settings
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


import secrets

def generate_test_password() -> str:
    """Generate a dynamic, strong password meeting minimum requirements for tests."""
    return f"P@ss_{secrets.token_urlsafe(16)}"

DEFAULT_TEST_PASSWORD = generate_test_password()


def register_user(client: TestClient, email: str = "test@example.com", password: str = DEFAULT_TEST_PASSWORD) -> dict:
    """Helper: register a user and return response json."""
    return client.post("/api/auth/register", json={"email": email, "password": password})


def login_user(client: TestClient, email: str = "test@example.com", password: str = DEFAULT_TEST_PASSWORD) -> TestClient:
    """Helper: login and return client (cookies auto-stored)."""
    client.post("/api/auth/login", json={"email": email, "password": password})
    return client


def create_authenticated_client(client: TestClient, email: str = "test@example.com", password: str = DEFAULT_TEST_PASSWORD) -> TestClient:
    """Helper: register + login, return authenticated client."""
    register_user(client, email, password)
    return login_user(client, email, password)
