"""Tests for Phase 2a: Lazy Registration (guest sessions).

These tests specify the lazy-registration behaviour. They assume the
guest-session routes/middleware in ``main.py`` are implemented:

* middleware creates a ``GuestSessionTable`` row + sets the ``guest_session_id``
  cookie (max_age=86400) on requests without a ``session_id`` cookie
* ``POST /api/v1/tailor`` is rate-limited per guest (2nd request -> 429)
* ``POST /api/v1/auth/register`` reads the ``guest_session_id`` cookie and,
  when present, merges guest data and sets ``UserTable.was_guest = True``
* ``POST /api/v1/auth/login`` merges the guest session but does NOT touch
  ``was_guest``
* register merge emits an ``AnalyticsEventTable`` row

``was_guest`` is asserted against the persisted ``UserTable`` (mock store),
because ``UserResponse`` does not yet expose ``was_guest``.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient
from main import app
from models import SessionTable

client = TestClient(app)


def _mock_session():
    return app.state._mock_session


def _guest_sessions():
    return _mock_session()._guest_sessions


def _analytics_events():
    return _mock_session()._analytics_events


def _users():
    return _mock_session()._users


def _stored_user(user_id):
    return next((u for u in _users().values() if str(u.id) == str(user_id)), None)


def _register(email="alice@example.com", password="Secret1234!", guest_session_id=None):
    if guest_session_id is not None:
        client.cookies.set("guest_session_id", str(guest_session_id))
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _verify_email(email="alice@example.com"):
    mock_session = _mock_session()
    user = next((u for u in _users().values() if u.email == email), None)
    assert user is not None, f"user {email} not found"
    token_row = next(
        (t for t in mock_session._email_verification_tokens.values() if t.user_id == user.id),
        None,
    )
    assert token_row is not None, f"no verification token for {email}"
    resp = client.post("/api/v1/auth/verify-email", json={"token": token_row.token})
    assert resp.status_code == 200, resp.text


# ── Mock store tests (verify the conftest changes) ──────────────────────


def test_mock_store_guest_session_round_trip():
    """GuestSessionTable and AnalyticsEventTable round-trip through the mock."""
    from models import AnalyticsEventTable, GuestSessionTable

    session = _mock_session()

    guest = GuestSessionTable(
        id=uuid4(),
        ip_address="127.0.0.1",
        tailor_runs_count=0,
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )
    session.add(guest)
    assert str(guest.id) in session._guest_sessions

    fetched = session._guest_sessions.get(str(guest.id))
    assert fetched is not None
    assert fetched.ip_address == "127.0.0.1"

    event = AnalyticsEventTable(
        id=uuid4(),
        event="register_merge",
        guest_session_id=guest.id,
        metadata_json={},
    )
    session.add(event)
    assert str(event.id) in session._analytics_events

    fetched_event = session._analytics_events.get(str(event.id))
    assert fetched_event is not None
    assert fetched_event.event == "register_merge"

    session._guest_sessions.pop(str(guest.id), None)
    assert str(guest.id) not in session._guest_sessions
    session._analytics_events.pop(str(event.id), None)
    assert str(event.id) not in session._analytics_events


# ── Route / behaviour tests (require main.py guest routes) ──────────────


def test_tailor_creates_guest_session():
    """POST /api/v1/tailor creates guest session + sets cookie for unauthenticated request."""
    client.cookies.clear()
    before = len(_guest_sessions())
    resp = client.post("/api/v1/tailor", json={"job_description": "Senior Engineer"})
    assert resp.status_code == 200, resp.text
    guest_cookie = resp.cookies.get("guest_session_id")
    assert guest_cookie is not None
    assert len(_guest_sessions()) == before + 1


def test_guest_cookie_max_age_86400():
    """R1: _set_guest_cookie sets max_age=86400 (24h)."""
    client.cookies.clear()
    resp = client.post("/api/v1/tailor", json={"job_description": "Senior Engineer"})
    set_cookie = resp.headers.get("set-cookie", "")
    assert "guest_session_id=" in set_cookie
    assert "Max-Age=86400" in set_cookie


def test_guest_tailor_rate_limit_cap():
    """2nd tailor request returns 403 (per-guest cap: GUEST_LIMIT_REACHED)."""
    client.cookies.clear()
    resp1 = client.post("/api/v1/tailor", json={"job_description": "Senior Engineer"})
    assert resp1.status_code in (200, 201), resp1.text
    # Carry the guest session cookie to the next request (Secure cookies
    # aren't sent over httpx TestClient's HTTP connection)
    guest_cookie = resp1.cookies.get("guest_session_id")
    assert guest_cookie is not None
    client.cookies.set("guest_session_id", guest_cookie)
    resp2 = client.post("/api/v1/tailor", json={"job_description": "Senior Engineer"})
    assert resp2.status_code == 403, resp2.text
    assert "GUEST_LIMIT_REACHED" in resp2.text


def test_register_merge_with_guest_sets_was_guest_true():
    """S2 Option A: register with a guest cookie sets user.was_guest = True."""
    client.cookies.clear()
    resp = client.post("/api/v1/tailor", json={"job_description": "Senior Engineer"})
    guest_cookie = resp.cookies.get("guest_session_id")
    assert guest_cookie is not None
    client.cookies.set("guest_session_id", guest_cookie)

    user = _register()
    stored = _stored_user(user["id"])
    assert stored is not None
    assert stored.was_guest is True


def test_direct_register_was_guest_false():
    """Register without a guest cookie: user.was_guest = False."""
    client.cookies.clear()
    user = _register()
    stored = _stored_user(user["id"])
    assert stored is not None
    assert stored.was_guest is False


def test_login_merge_was_guest_unchanged():
    """B2: login merge does not alter was_guest."""
    client.cookies.clear()
    resp = client.post("/api/v1/tailor", json={"job_description": "Senior Engineer"})
    guest_cookie = resp.cookies.get("guest_session_id")
    assert guest_cookie is not None
    client.cookies.set("guest_session_id", guest_cookie)

    user = _register()
    assert _stored_user(user["id"]).was_guest is True

    resp = client.post(
        "/api/v1/auth/login",
        json={"email": user["email"], "password": "Secret1234!"},
    )
    assert resp.status_code == 200, resp.text
    assert _stored_user(user["id"]).was_guest is True  # unchanged from prior value


def test_analytics_event_emitted_on_register_merge():
    """B1: register merge emits an AnalyticsEventTable row."""
    client.cookies.clear()
    resp = client.post("/api/v1/tailor", json={"job_description": "Senior Engineer"})
    guest_cookie = resp.cookies.get("guest_session_id")
    assert guest_cookie is not None
    client.cookies.set("guest_session_id", guest_cookie)

    before = len(_analytics_events())
    _register()
    after = len(_analytics_events())
    assert after == before + 1

    events = list(_analytics_events().values())
    register_merge = [e for e in events if e.event == "register_completed"]
    assert len(register_merge) >= 1


def test_stale_session_cookie_self_heals_on_login():
    """F6: a stale session_id cookie self-heals on next valid login."""
    user = _register()
    _verify_email(user["email"])
    stale_session_id = client.cookies.get("session_id")
    assert stale_session_id is not None

    # Make the session stale by removing the server-side session row while
    # leaving the (now stale) cookie on the client.
    session = _mock_session()
    session.delete(session.get(SessionTable, stale_session_id))

    resp = client.post(
        "/api/v1/auth/login",
        json={"email": user["email"], "password": "Secret1234!"},
    )
    assert resp.status_code == 200, resp.text
    new_session_id = resp.cookies.get("session_id")
    assert new_session_id is not None
    assert new_session_id != stale_session_id

    client.cookies.set("session_id", new_session_id)
    assert client.get("/api/v1/auth/me").status_code == 200


def test_anonymous_me_does_not_set_guest_cookie():
    """Anonymous GET /api/v1/auth/me returns 401 with no guest cookie and no new guest session."""
    client.cookies.clear()
    before = len(_guest_sessions())
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401, resp.text
    assert resp.cookies.get("guest_session_id") is None
    assert len(_guest_sessions()) == before  # no new guest session created


def test_guest_status_returns_correct_actor():
    """GET /api/v1/auth/guest-status returns "anonymous" for unauthenticated
    requests, never creates a session."""
    client.cookies.clear()
    before = len(_guest_sessions())
    resp = client.get("/api/v1/auth/guest-status")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["actor"] == "anonymous"
    assert data["tailor_runs_remaining"] in (None, 1)
    assert "guest_session_id" not in data
    assert len(_guest_sessions()) == before  # no session created


def test_rate_limiting_on_guest_tailoring():
    """6 POST /api/v1/tailor requests from same IP -> 429 on 6th (IP rate limit)."""
    client.cookies.clear()
    # First 5 requests pass IP rate limit (1st gets 200, rest get 403 per-guest cap)
    for _ in range(5):
        client.post("/api/v1/tailor", json={"job_description": "Senior Engineer"})
    # 6th request hits IP rate limit -> 429
    resp6 = client.post("/api/v1/tailor", json={"job_description": "Senior Engineer"})
    assert resp6.status_code == 429, resp6.text


def test_rate_limit_buckets_are_independent_per_forwarded_ip(monkeypatch):
    """Rate-limit buckets keyed by resolved client IP, not just TestClient host.

    With TRUSTED_PROXY_HOPS=1, X-Forwarded-For determines the IP.
    Two different forwarded IPs must have independent rate-limit buckets.
    """
    from unittest.mock import MagicMock

    import main
    from fastapi import HTTPException

    monkeypatch.setattr(main.settings, "trusted_proxy_hops", 1)
    main._rate_limit_attempts.clear()

    def make_request(xff: str):
        req = MagicMock()
        req.client.host = "testserver"
        req.headers.get = MagicMock(return_value=xff)
        return req

    req_a = make_request("10.0.0.1, 192.168.1.1")
    req_b = make_request("10.0.0.2, 192.168.1.1")

    # Exhaust bucket A (5 requests = limit)
    for _ in range(5):
        main._check_rate_limit(req_a, "tailor")

    # Bucket A is now rate-limited
    limited = False
    try:
        main._check_rate_limit(req_a, "tailor")
    except HTTPException as exc:
        limited = True
        assert exc.status_code == 429
    assert limited, "IP 10.0.0.1 should be rate-limited"

    # Bucket B is independent and still passes
    main._check_rate_limit(req_b, "tailor")
