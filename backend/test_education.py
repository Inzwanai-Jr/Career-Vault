"""Tests for the education endpoint."""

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


def test_create_education_success():
    """Create an education entry after creating a profile."""
    _auth()
    # First create a profile
    profile_response = client.post(
        "/api/v1/profile",
        json={
            "full_name": "Jane Doe",
            "headline": "Software Engineer",
        },
    )
    assert profile_response.status_code == 201

    # Now create an education entry
    response = client.post(
        "/api/v1/profile/education",
        json={
            "institution": "Tech University",
            "degree": "Bachelor of Science",
            "field_of_study": "Computer Science",
            "start_date": "2020-09-01",
            "end_date": "2024-05-01",
            "gpa": 3.8,
            "honors": "cum laude",
            "description": "Relevant coursework: databases, algorithms",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["institution"] == "Tech University"
    assert data["degree"] == "Bachelor of Science"
    assert data["field_of_study"] == "Computer Science"
    assert data["start_date"] == "2020-09-01"
    assert data["end_date"] == "2024-05-01"
    assert data["gpa"] == 3.8
    assert data["honors"] == "cum laude"
    assert data["description"] == "Relevant coursework: databases, algorithms"
    assert "id" in data
    assert "profile_id" in data
    assert "created_at" in data
    assert "updated_at" in data


def test_create_education_no_profile():
    """Create education without a profile returns 404."""
    _auth()
    response = client.post(
        "/api/v1/profile/education",
        json={
            "institution": "Tech University",
            "degree": "Bachelor of Science",
        },
    )
    assert response.status_code == 404
    assert "Profile not found" in response.json()["detail"]


def test_create_education_minimal_fields():
    """Create education with only required fields."""
    _auth()
    client.post(
        "/api/v1/profile",
        json={"full_name": "John Smith"},
    )

    response = client.post(
        "/api/v1/profile/education",
        json={
            "institution": "State College",
            "degree": "Associate Degree",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["institution"] == "State College"
    assert data["degree"] == "Associate Degree"
    assert data["field_of_study"] is None
    assert data["gpa"] is None


def test_create_education_all_fields():
    """Create education with all optional fields populated."""
    _auth()
    client.post(
        "/api/v1/profile",
        json={"full_name": "Alice Johnson"},
    )

    response = client.post(
        "/api/v1/profile/education",
        json={
            "institution": "University of Code",
            "degree": "Master of Science",
            "field_of_study": "Distributed Systems",
            "start_date": "2021-01-15",
            "end_date": "2023-05-20",
            "gpa": 3.9,
            "honors": "magna cum laude",
            "activities": "Hackathon club, TA",
            "description": "Thesis on distributed consensus",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["institution"] == "University of Code"
    assert data["degree"] == "Master of Science"
    assert data["field_of_study"] == "Distributed Systems"
    assert data["start_date"] == "2021-01-15"
    assert data["end_date"] == "2023-05-20"
    assert data["gpa"] == 3.9
    assert data["honors"] == "magna cum laude"
    assert data["activities"] == "Hackathon club, TA"
    assert data["description"] == "Thesis on distributed consensus"
