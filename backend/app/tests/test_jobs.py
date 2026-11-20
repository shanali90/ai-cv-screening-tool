"""Tests for job management endpoints: /api/jobs/*"""

from app.tests.conftest import create_authenticated_client, register_user, login_user


SAMPLE_JOB = {
    "title": "Senior Python Developer",
    "description": "We need a senior Python developer with FastAPI experience.",
    "required_skills": ["Python", "FastAPI", "SQL"],
    "required_experience_years": 5,
}


def _create_job(client, job_data=None):
    """Helper: create a job and return the response."""
    data = job_data or SAMPLE_JOB
    return client.post("/api/jobs/", json=data)


def test_create_job(client):
    """Creating a job should return 201 with all fields, candidate_count=0, version=1."""
    authed = create_authenticated_client(client)
    resp = _create_job(authed)
    assert resp.status_code == 201, f"Expected 201, got {resp.status_code}"
    data = resp.json()
    assert data["title"] == SAMPLE_JOB["title"]
    assert data["description"] == SAMPLE_JOB["description"]
    assert data["required_skills"] == SAMPLE_JOB["required_skills"]
    assert data["required_experience_years"] == SAMPLE_JOB["required_experience_years"]
    assert data["candidate_count"] == 0, "New job should have 0 candidates"
    assert data["version"] == 1, "New job should be version 1"
    assert "id" in data
    assert "user_id" in data
    assert "created_at" in data


def test_list_jobs(client):
    """Listing jobs should return all jobs belonging to the user."""
    authed = create_authenticated_client(client)
    _create_job(authed)
    _create_job(authed, {**SAMPLE_JOB, "title": "Junior Developer"})

    resp = authed.get("/api/jobs/")
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    data = resp.json()
    assert len(data) == 2, f"Expected 2 jobs, got {len(data)}"


def test_get_job(client):
    """Getting a specific job by ID should return all fields."""
    authed = create_authenticated_client(client)
    create_resp = _create_job(authed)
    job_id = create_resp.json()["id"]

    resp = authed.get(f"/api/jobs/{job_id}")
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    data = resp.json()
    assert data["id"] == job_id
    assert data["title"] == SAMPLE_JOB["title"]
    assert data["required_skills"] == SAMPLE_JOB["required_skills"]


def test_update_job_title_only(client):
    """Updating only the title should NOT increment the version."""
    authed = create_authenticated_client(client)
    create_resp = _create_job(authed)
    job_id = create_resp.json()["id"]

    resp = authed.put(f"/api/jobs/{job_id}", json={"title": "Updated Title"})
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    data = resp.json()
    assert data["title"] == "Updated Title"
    assert data["version"] == 1, "Version should stay 1 when only title changes"


def test_update_job_skills(client):
    """Updating required_skills should increment the version."""
    authed = create_authenticated_client(client)
    create_resp = _create_job(authed)
    job_id = create_resp.json()["id"]

    resp = authed.put(f"/api/jobs/{job_id}", json={"required_skills": ["Go", "Kubernetes"]})
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    data = resp.json()
    assert data["required_skills"] == ["Go", "Kubernetes"]
    assert data["version"] == 2, "Version should increment to 2 when skills change"


def test_delete_job(client):
    """Deleting a job should return 204, and subsequent GET should return 404."""
    authed = create_authenticated_client(client)
    create_resp = _create_job(authed)
    job_id = create_resp.json()["id"]

    resp = authed.delete(f"/api/jobs/{job_id}")
    assert resp.status_code == 204, f"Expected 204, got {resp.status_code}"

    resp = authed.get(f"/api/jobs/{job_id}")
    assert resp.status_code == 404, f"Expected 404 after deletion, got {resp.status_code}"
    error = resp.json()["error"]
    assert error["code"] == "NOT_FOUND"


def test_job_ownership_isolation(client):
    """User B should not see or access User A's jobs."""
    # User A creates a job
    authed_a = create_authenticated_client(client, email="usera@example.com")
    create_resp = _create_job(authed_a)
    job_id = create_resp.json()["id"]

    # User B registers and logs in
    register_user(client, email="userb@example.com")
    authed_b = login_user(client, email="userb@example.com")

    # User B lists jobs — should see 0
    resp = authed_b.get("/api/jobs/")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 0, "User B should see 0 jobs"

    # User B tries to get User A's job — should get 404
    resp = authed_b.get(f"/api/jobs/{job_id}")
    assert resp.status_code == 404, f"Expected 404, got {resp.status_code}"
    error = resp.json()["error"]
    assert error["code"] == "NOT_FOUND"


def test_create_job_validation(client):
    """Creating a job with missing required fields should return 422."""
    authed = create_authenticated_client(client)
    # Missing title
    resp = authed.post("/api/jobs/", json={
        "description": "Some description",
        "required_skills": ["Python"],
        "required_experience_years": 3,
    })
    assert resp.status_code == 422, f"Expected 422, got {resp.status_code}"
