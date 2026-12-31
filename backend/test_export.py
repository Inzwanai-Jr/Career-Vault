"""Tests for export analytics emit (Q4 fix)."""

from unittest.mock import patch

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


def _analytics_events():
    return app.state._mock_session._analytics_events


def test_export_completed_emits(tmp_path):
    """POST /api/v1/export emits an export_completed analytics event after success."""
    _register("exporter@example.com")
    _verify("exporter@example.com")

    mock_session = app.state._mock_session
    user = next(u for u in mock_session._users.values() if u.email == "exporter@example.com")

    before = len(_analytics_events())

    fake_path = tmp_path / "fake_export.pdf"
    fake_path.write_bytes(b"%PDF-1.4 fake")

    with patch("main.export_achievements", return_value=fake_path):
        resp = client.post(
            "/api/v1/export",
            json={"format": "pdf", "title": "Test Export"},
        )

    assert resp.status_code == 200, resp.text

    after = len(_analytics_events())
    assert after == before + 1

    events = list(_analytics_events().values())
    export_completed = [e for e in events if e.event == "export_completed"]
    assert len(export_completed) >= 1
    assert export_completed[-1].user_id == user.id


def test_events_endpoint_accepts_export_clicked():
    """POST /api/v1/events accepts export_clicked and returns 200 (Q2 confirmation)."""
    client.cookies.clear()
    resp = client.post("/api/v1/events", json={"event": "export_clicked"})
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"status": "ok"}
