"""Tests for recruiter directory and visibility opt-in."""

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def _register(email, password="Secret1234!", role="job_seeker"):
    """Register a user and set the session cookie on the shared client."""
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "role": role},
    )
    assert resp.status_code == 201, resp.text
    session_id = resp.cookies.get("session_id")
    assert session_id is not None
    client.cookies.set("session_id", session_id)


def _verify(email):
    """Verify a registered user's email via the mock token store."""
    mock_session = app.state._mock_session
    user = next((u for u in mock_session._users.values() if u.email == email), None)
    assert user is not None, f"user {email} not found"
    token_row = next(
        (t for t in mock_session._email_verification_tokens.values() if t.user_id == user.id),
        None,
    )
    assert token_row is not None, f"no verification token for {email}"
    resp = client.post("/api/v1/auth/verify-email", json={"token": token_row.token})
    assert resp.status_code == 200, resp.text


def _auth(email, password="Secret1234!", role="job_seeker", verified=True):
    """Register + optionally verify a user, leaving their session cookie active."""
    _register(email, password, role)
    if verified:
        _verify(email)


def _set_session(email):
    """Re-point the shared client cookie at an existing user's session."""
    mock_session = app.state._mock_session
    user = next((u for u in mock_session._users.values() if u.email == email), None)
    assert user is not None, f"user {email} not found"
    session_row = next((s for s in mock_session._sessions.values() if s.user_id == user.id), None)
    assert session_row is not None, f"no session for {email}"
    client.cookies.set("session_id", str(session_row.id))


def test_visibility_opt_in_defaults_false():
    """A newly created profile has visibility_opt_in == False by default."""
    _auth("seeker@example.com", verified=True)
    client.post("/api/v1/profile", json={"full_name": "Seeker One"})
    resp = client.get("/api/v1/profile")
    assert resp.status_code == 200, resp.text
    assert resp.json()["visibility_opt_in"] is False


def test_patch_visibility_opt_in_persists():
    """A verified user can PATCH visibility_opt_in to True and it persists."""
    _auth("seeker@example.com", verified=True)
    client.post("/api/v1/profile", json={"full_name": "Seeker One"})
    resp = client.patch("/api/v1/profile", json={"visibility_opt_in": True})
    assert resp.status_code == 200, resp.text
    assert resp.json()["visibility_opt_in"] is True
    get_resp = client.get("/api/v1/profile")
    assert get_resp.json()["visibility_opt_in"] is True


def test_recruiter_directory_access_recruiter():
    """An authenticated recruiter gets 200 and a list from the directory."""
    _auth("recruiter@example.com", role="recruiter", verified=True)
    resp = client.get("/api/v1/recruiters/directory")
    assert resp.status_code == 200, resp.text
    assert isinstance(resp.json(), list)


def test_recruiter_directory_job_seeker_denied():
    """An authenticated job seeker gets 403 from the directory."""
    _auth("seeker@example.com", verified=True)
    client.post("/api/v1/profile", json={"full_name": "Seeker", "visibility_opt_in": True})
    resp = client.get("/api/v1/recruiters/directory")
    assert resp.status_code == 403


def test_recruiter_directory_only_opted_in_job_seekers():
    """Only job seekers with visibility_opt_in == True appear in the directory."""
    _auth("recruiter@example.com", role="recruiter", verified=True)
    # Recruiter opts in - must NOT appear (role != job_seeker)
    client.post("/api/v1/profile", json={"full_name": "Recruiter", "visibility_opt_in": True})
    _auth("seeker_in@example.com", verified=True)
    client.post("/api/v1/profile", json={"full_name": "Opted In", "visibility_opt_in": True})
    _auth("seeker_out@example.com", verified=True)
    client.post("/api/v1/profile", json={"full_name": "Opted Out", "visibility_opt_in": False})

    _set_session("recruiter@example.com")
    resp = client.get("/api/v1/recruiters/directory")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert len(data) == 1
    assert data[0]["full_name"] == "Opted In"


def test_recruiter_directory_excludes_private_fields():
    """Directory responses exclude email and phone."""
    _auth("recruiter@example.com", role="recruiter", verified=True)
    _auth("seeker@example.com", verified=True)
    client.post(
        "/api/v1/profile",
        json={
            "full_name": "Private Seeker",
            "email": "seeker@example.com",
            "phone": "555-1234",
            "visibility_opt_in": True,
        },
    )
    _set_session("recruiter@example.com")
    resp = client.get("/api/v1/recruiters/directory")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert len(data) == 1
    assert "email" not in data[0]
    assert "phone" not in data[0]


def test_recruiter_directory_unverified_denied():
    """An unverified user gets 403 from the directory."""
    _auth("seeker@example.com", verified=False)
    resp = client.get("/api/v1/recruiters/directory")
    assert resp.status_code == 403
