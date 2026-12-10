import os
import secrets
from uuid import uuid4

import pytest
import requests  


############################################################
# Configuration and test fixtures
############################################################


@pytest.fixture(scope="module")
def base_url():
    url = os.getenv("SECURENOTES_BASE_URL")

    if not url:
        pytest.skip("SECURENOTES_BASE_URL not configured")

    return url.rstrip("/")


@pytest.fixture
def api(base_url):
    def send(method, path, **kwargs):
        return requests.request(
            method,
            f"{base_url}{path}",
            timeout=30,
            **kwargs
        )

    return send


@pytest.fixture
def make_user(api):
    def create():
        credentials = {
            "username": f"integration_{uuid4().hex}",
            "password": secrets.token_urlsafe(24)
        }

        response = api(
            "POST", "/register", json=credentials
        )
        assert response.status_code == 201

        response = api(
            "POST", "/login", json=credentials
        )
        assert response.status_code == 200

        token = response.json()["access_token"]

        return {"Authorization": f"Bearer {token}"}

    return create

############################################################
# Health and authentication tests
############################################################

def test_health(api):
    response = api("GET", "/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_security_headers(api):
    response = api("GET", "/health")

    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Cross-Origin-Resource-Policy"] == "same-origin"


def test_missing_token(api):
    response = api("GET", "/notes")

    assert response.status_code == 401
    assert response.json()["error"] == "authentication_required"


def test_invalid_token(api):
    response = api(
        "GET", "/notes",
        headers={"Authorization": "Bearer invalid"}
    )

    assert response.status_code == 422
    assert response.json()["error"] == "invalid_token"

    
def test_logout_revokes_token(api, make_user):
    headers = make_user()

    response = api("GET", "/notes", headers=headers)
    assert response.status_code == 200

    response = api("DELETE", "/logout", headers=headers)
    assert response.status_code == 200

    response = api("GET", "/notes", headers=headers)
    assert response.status_code == 401
    assert response.json()["error"] == "token_revoked"
    

############################################################
# Full CRUD and BOLA Intgegration
############################################################

def test_note_lifecycle_and_ownership(api, make_user):
    owner = make_user()
    other = make_user()

    response = api(
        "POST", "/notes",
        headers=owner,
        json={"content": "AWS integration test"}
    )

    assert response.status_code == 201

    note_id = response.json()["id"]
    path = f"/notes/{note_id}"

    try:
        # Owner can read their note.
        response = api("GET", "/notes", headers=owner)

        assert response.status_code == 200
        assert any(
            note["id"] == note_id
            for note in response.json()
        )

        # Owner can update their note.
        response = api(
            "PUT", path,
            headers=owner,
            json={"content": "Updated integration test"}
        )

        assert response.status_code == 200
        assert response.json()["content"] == "Updated integration test"

        # Other user cannot see the note.
        response = api("GET", "/notes", headers=other)

        assert response.status_code == 200
        assert all(
            note["id"] != note_id
            for note in response.json()
        )

        # Other user cannot modify the note.
        response = api(
            "PUT", path,
            headers=other,
            json={"content": "Unauthorized modification"}
        )

        assert response.status_code == 404

        # Other user cannot delete the note.
        response = api("DELETE", path, headers=other)

        assert response.status_code == 404

        # Verify the unauthorized requests changed nothing.
        response = api("GET", "/notes", headers=owner)

        assert response.status_code == 200

        note = next(
            n for n in response.json()
            if n["id"] == note_id
        )

        assert note["content"] == "Updated integration test"

    finally:
        # Clean up our test data.
        response = api("DELETE", path, headers=owner)

    assert response.status_code == 204

    # Verify deletion persisted.
    response = api("GET", "/notes", headers=owner)

    assert response.status_code == 200
    assert all(
        note["id"] != note_id
        for note in response.json()
    )    

# A few important considerations
# - These tests create three disposable user accounts per run. Notes are cleaned up, but the accounts remain because SecureNotes doesn't currently expose a user deletion endpoint.
# - Your deployed code limits registration to 20 requests per hour and login to five per minute. Repeated test runs may produce HTTP 429 responses.
# - No production credentials, JWT secrets, or database connection strings are needed to run these tests. 