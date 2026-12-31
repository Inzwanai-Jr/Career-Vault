"""Tests for the verifier endpoint."""

from __future__ import annotations

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def _auth():
    """Register a user so the session cookie is set on the shared client."""
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": "user@example.com", "password": "Secret1234!"},
    )
    assert resp.status_code == 201, resp.text
    # TestClient drops Secure cookies over HTTP; re-set so it is sent back.
    session_id = resp.cookies.get("session_id")
    assert session_id is not None
    client.cookies.set("session_id", session_id)
    # Verify email so write endpoints (require verified user) work.
    mock_session = app.state._mock_session
    user = next((u for u in mock_session._users.values() if u.email == "user@example.com"), None)
    assert user is not None
    token = next(
        (t for t in mock_session._email_verification_tokens.values() if t.user_id == user.id), None
    )
    assert token is not None
    resp = client.post("/api/v1/auth/verify-email", json={"token": token.token})
    assert resp.status_code == 200, resp.text


def test_verify_empty_database():
    """Verify returns empty matches when no atoms exist."""
    _auth()
    response = client.post(
        "/api/v1/verify",
        json={
            "action": "Built a REST API",
            "tools": ["Python", "FastAPI"],
            "metrics": [{"value": 50, "unit": "%", "description": "latency reduction"}],
            "detail": "Reduced p95 latency by 50% using async patterns",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["matches"] == []
    assert data["query_action"] == "Built a REST API"
    assert data["threshold"] == 0.78


def test_verify_with_atom():
    """Verify returns matches when similar atom exists."""
    _auth()
    # First create an atom
    create_response = client.post(
        "/api/v1/atoms",
        json={
            "context": {
                "kind": "experience",
                "employer": "TechCorp",
                "role_title": "Backend Engineer",
                "start_date": "2023-01-01",
                "end_date": "2024-01-01",
            },
            "action": "Built a REST API with FastAPI",
            "tools": ["Python", "FastAPI", "PostgreSQL"],
            "metrics": [{"value": 50, "unit": "%", "description": "p95 latency reduction"}],
            "detail": "Reduced p95 latency by 50% using async patterns",
            "source": "self_reported",
        },
    )
    assert create_response.status_code == 201

    # Now verify a similar bullet
    response = client.post(
        "/api/v1/verify",
        json={
            "action": "Built a REST API with FastAPI",
            "tools": ["Python", "FastAPI"],
            "metrics": [{"value": 50, "unit": "%", "description": "latency reduction"}],
            "detail": "Reduced p95 latency by 50% using async patterns",
        },
    )
    assert response.status_code == 200
    data = response.json()
    # Should have at least one match (the exact match should score high)
    assert len(data["matches"]) >= 1
    assert data["query_action"] == "Built a REST API with FastAPI"


def test_verify_top_k():
    """Verify respects top_k parameter."""
    _auth()
    # Create multiple atoms
    for i in range(3):
        client.post(
            "/api/v1/atoms",
            json={
                "context": {
                    "kind": "experience",
                    "employer": f"Company{i}",
                    "role_title": "Engineer",
                    "start_date": "2023-01-01",
                },
                "action": f"Built feature {i}",
                "tools": ["Python"],
                "metrics": [],
                "detail": f"Description {i}",
                "source": "self_reported",
            },
        )

    # Request top_k=2
    response = client.post(
        "/api/v1/verify",
        json={
            "action": "Built feature 0",
            "tools": ["Python"],
            "metrics": [],
            "detail": "Description 0",
            "top_k": 2,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["matches"]) <= 2


def test_verify_invalid_top_k():
    """Verify rejects invalid top_k values."""
    _auth()
    response = client.post(
        "/api/v1/verify",
        json={
            "action": "Test",
            "tools": [],
            "metrics": [],
            "top_k": 25,  # exceeds max of 20
        },
    )
    assert response.status_code == 422  # Validation error
