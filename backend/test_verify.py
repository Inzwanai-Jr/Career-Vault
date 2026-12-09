"""Tests for the verifier endpoint."""

from __future__ import annotations

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_verify_empty_database():
    """Verify returns empty matches when no atoms exist."""
    response = client.post(
        "/api/v1/verify",
        json={
            "action": "Built a REST API",
            "tools": ["Python", "FastAPI"],
            "metrics": [
                {"value": 50, "unit": "%", "description": "latency reduction"}
            ],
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
            "metrics": [
                {"value": 50, "unit": "%", "description": "p95 latency reduction"}
            ],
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
            "metrics": [
                {"value": 50, "unit": "%", "description": "latency reduction"}
            ],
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