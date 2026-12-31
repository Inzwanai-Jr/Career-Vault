"""Tests for authentication endpoints."""

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def _register(email="alice@example.com", password="Secret1234!"):
    """Register a user and keep the session cookie on the shared client."""
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 201, resp.text
    session_id = resp.cookies.get("session_id")
    assert session_id is not None
    client.cookies.set("session_id", session_id)
    return resp.json()


def _verify_email(email="alice@example.com"):
    """Verify a registered user's email via the mock token store + verify-email endpoint."""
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


def test_register_creates_user_and_sets_cookie():
    user = _register()
    assert user["email"] == "alice@example.com"
    assert user["role"] == "job_seeker"
    assert "id" in user


def test_register_duplicate_email_conflicts():
    _register()
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": "alice@example.com", "password": "Secret1234!"},
    )
    assert resp.status_code == 409


def test_login_returns_user_and_sets_cookie():
    _register()
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "Secret1234!"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.cookies.get("session_id") is not None


def test_login_wrong_password():
    _register()
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword!"},
    )
    assert resp.status_code == 401


def test_me_returns_current_user():
    _register()
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 200, resp.text
    assert resp.json()["email"] == "alice@example.com"


def test_me_without_session_is_401():
    client.cookies.clear()
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401


def test_logout_clears_session():
    _register()
    resp = client.post("/api/v1/auth/logout")
    assert resp.status_code == 204, resp.text
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401


def test_atoms_are_isolated_by_user():
    # Alice creates an atom
    _register("alice@example.com", "Secret1234!")
    _verify_email("alice@example.com")
    create_resp = client.post(
        "/api/v1/atoms",
        json={
            "context": {
                "kind": "experience",
                "employer": "Acme",
                "role_title": "Dev",
                "start_date": "2023-01-01",
            },
            "action": "Shipped feature",
            "tools": ["Python"],
            "metrics": [],
            "detail": "Shipped it",
            "source": "self_reported",
        },
    )
    assert create_resp.status_code == 201, create_resp.text

    alice_atoms = client.get("/api/v1/atoms")
    assert alice_atoms.status_code == 200
    assert len(alice_atoms.json()) >= 1

    # Bob registers in the same mock store; his atom list is empty (multi-tenant isolation)
    _register("bob@example.com", "Secret1234!")
    bob_atoms = client.get("/api/v1/atoms")
    assert bob_atoms.status_code == 200
    assert len(bob_atoms.json()) == 0
