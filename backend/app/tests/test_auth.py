"""Tests for authentication endpoints: /api/auth/*"""

from unittest.mock import patch
from app.config import Settings, get_settings
from app.tests.conftest import register_user, login_user, create_authenticated_client, DEFAULT_TEST_PASSWORD, generate_test_password


def test_register_first_user(client):
    """First user registration should succeed even with ALLOW_REGISTRATION=False."""
    resp = register_user(client)
    assert resp.status_code == 201, f"Expected 201, got {resp.status_code}"
    data = resp.json()
    assert "id" in data, "Response should contain user id"
    assert data["email"] == "test@example.com"


def test_register_duplicate_email(client):
    """Registering the same email twice should return 409 EMAIL_EXISTS."""
    register_user(client)
    resp = register_user(client)
    assert resp.status_code == 409, f"Expected 409, got {resp.status_code}"
    error = resp.json()["error"]
    assert error["code"] == "EMAIL_EXISTS", f"Expected EMAIL_EXISTS, got {error['code']}"
    assert error["message"] == "Email already registered"


def test_register_disabled_after_first_user(client):
    """With ALLOW_REGISTRATION=False and a user already existing, registration should be blocked."""
    # Register first user (always allowed)
    register_user(client, email="first@example.com")

    # Ensure ALLOW_REGISTRATION is False
    mock_settings = Settings(
        JWT_SECRET="test-secret-mock-settings-at-least-32-bytes-long",
        ALLOW_REGISTRATION=False,
    )
    from app.main import app
    app.dependency_overrides[get_settings] = lambda: mock_settings
    resp = register_user(client, email="second@example.com")

    assert resp.status_code == 403, f"Expected 403, got {resp.status_code}"
    error = resp.json()["error"]
    assert error["code"] == "REGISTRATION_DISABLED", f"Expected REGISTRATION_DISABLED, got {error['code']}"
    assert error["message"] == "Registration is disabled"


def test_login_success(client):
    """Login with valid credentials should return 200, set cookie, and return user data."""
    register_user(client)
    resp = client.post("/api/auth/login", json={"email": "test@example.com", "password": DEFAULT_TEST_PASSWORD})
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    data = resp.json()
    assert data["email"] == "test@example.com"
    assert "id" in data
    assert "access_token" in resp.cookies, "access_token cookie should be set"


def test_login_wrong_password(client):
    """Login with wrong password should return 401 INVALID_CREDENTIALS."""
    register_user(client)
    resp = client.post("/api/auth/login", json={"email": "test@example.com", "password": f"wrong_{generate_test_password()}"})
    assert resp.status_code == 401, f"Expected 401, got {resp.status_code}"
    error = resp.json()["error"]
    assert error["code"] == "INVALID_CREDENTIALS", f"Expected INVALID_CREDENTIALS, got {error['code']}"
    assert error["message"] == "Invalid email or password"


def test_login_nonexistent_email(client):
    """Login with unknown email should return 401 INVALID_CREDENTIALS."""
    resp = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": DEFAULT_TEST_PASSWORD})
    assert resp.status_code == 401, f"Expected 401, got {resp.status_code}"
    error = resp.json()["error"]
    assert error["code"] == "INVALID_CREDENTIALS"


def test_me_authenticated(client):
    """GET /me after login should return current user data."""
    authed = create_authenticated_client(client)
    resp = authed.get("/api/auth/me")
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    data = resp.json()
    assert data["email"] == "test@example.com"
    assert "id" in data


def test_me_no_token(client):
    """GET /me without login should return 401 UNAUTHORIZED."""
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401, f"Expected 401, got {resp.status_code}"
    error = resp.json()["error"]
    assert error["code"] == "UNAUTHORIZED"


def test_me_invalid_token(client):
    """GET /me with a garbage cookie should return 401."""
    client.cookies.set("access_token", "garbage")
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401, f"Expected 401, got {resp.status_code}"
    error = resp.json()["error"]
    assert error["code"] == "UNAUTHORIZED"


def test_logout(client):
    """After logout, /me should return 401."""
    authed = create_authenticated_client(client)

    # Confirm we are logged in
    resp = authed.get("/api/auth/me")
    assert resp.status_code == 200, "Should be authenticated before logout"

    # Logout
    resp = authed.post("/api/auth/logout")
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    assert resp.json()["message"] == "Logged out successfully"

    # /me should now fail
    resp = authed.get("/api/auth/me")
    assert resp.status_code == 401, "Should be unauthenticated after logout"
