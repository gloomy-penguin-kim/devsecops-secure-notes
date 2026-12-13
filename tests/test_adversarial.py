import json

import pytest
import jwt

from flask_jwt_extended import decode_token
from models import db, User, Note
import security_events


@pytest.mark.parametrize("algorithm", [
    "none",
    "HS384",
    "HS512",
])
def test_unexpected_jwt_algorithm(
    app, client, authenticated_user, algorithm
):
    user = authenticated_user()

    claims = decode_token(user["access_token"])

    key = (
        ""
        if algorithm == "none"
        else app.config["JWT_SECRET_KEY"]
    )

    token = jwt.encode(
        claims,
        key,
        algorithm=algorithm
    )

    response = client.get(
        "/notes",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 422
    assert response.json["error"] == "invalid_token"


def test_note_creation_ignores_supplied_owner(
    client, authenticated_user
):
    owner = authenticated_user()
    other = authenticated_user()

    response = client.post(
        "/notes",
        headers=owner["headers"],
        json={
            "content": "Ownership manipulation test",
            "user_id": other["id"]
        }
    )

    assert response.status_code == 201

    note = db.session.get(
        Note, response.json["id"]
    )

    assert note.user_id == owner["id"]
    assert note.user_id != other["id"]


def test_note_update_cannot_transfer_ownership(
    client, authenticated_user
):
    owner = authenticated_user()
    other = authenticated_user()

    created = client.post(
        "/notes",
        headers=owner["headers"],
        json={"content": "Original content"}
    )

    assert created.status_code == 201

    note_id = created.json["id"]

    response = client.put(
        f"/notes/{note_id}",
        headers=owner["headers"],
        json={
            "content": "Updated content",
            "user_id": other["id"]
        }
    )

    assert response.status_code == 200

    note = db.session.get(Note, note_id)

    assert note.user_id == owner["id"]
    assert note.content == "Updated content"    

def test_login_rate_limit_isolates_clients(client):
    credentials = {
        "username": "unknown_user",
        "password": "incorrect-password"
    }

    for _ in range(5):
        response = client.post(
            "/login",
            json=credentials,
            environ_overrides={
                "REMOTE_ADDR": "192.0.2.10"
            }
        )

        assert response.status_code == 401

    blocked = client.post(
        "/login",
        json=credentials,
        environ_overrides={
            "REMOTE_ADDR": "192.0.2.10"
        }
    )

    assert blocked.status_code == 429

    other_client = client.post(
        "/login",
        json=credentials,
        environ_overrides={
            "REMOTE_ADDR": "192.0.2.20"
        }
    )

    assert other_client.status_code == 401    

def test_forwarded_header_cannot_bypass_rate_limit(client):
    credentials = {
        "username": "unknown_user",
        "password": "incorrect-password"
    }

    for i in range(5):
        response = client.post(
            "/login",
            json=credentials,
            headers={
                "X-Forwarded-For": f"192.0.2.{i + 1}"
            },
            environ_overrides={
                "REMOTE_ADDR": "192.0.2.100"
            }
        )

        assert response.status_code == 401

    response = client.post(
        "/login",
        json=credentials,
        headers={
            "X-Forwarded-For": "192.0.2.200"
        },
        environ_overrides={
            "REMOTE_ADDR": "192.0.2.100"
        }
    )

    assert response.status_code == 429    

@pytest.mark.parametrize(
    "username_length,expected_status",
    [
        (2, 400),
        (3, 201),
        (4, 201),
        (79, 201),
        (80, 201),
        (81, 400),
    ]
)
def test_username_length_boundaries(
    client, username_length, expected_status
):
    response = client.post(
        "/register",
        json={
            "username": "u" * username_length,
            "password": "local-test-password"
        }
    )

    assert response.status_code == expected_status    

@pytest.mark.parametrize(
    "password_length,expected_status",
    [
        (11, 400),
        (12, 201),
        (13, 201),
        (127, 201),
        (128, 201),
        (129, 400),
    ]
)
def test_password_length_boundaries(
    client, password_length, expected_status
):
    response = client.post(
        "/register",
        json={
            "username": "boundary_test",
            "password": "p" * password_length
        }
    )

    assert response.status_code == expected_status    

@pytest.mark.parametrize(
    "content_length,expected_status",
    [
        (0, 400),
        (1, 201),
        (2, 201),
        (4999, 201),
        (5000, 201),
        (5001, 400),
    ]
)
def test_note_length_boundaries(
    client,
    authenticated_user,
    content_length,
    expected_status
):
    user = authenticated_user()

    response = client.post(
        "/notes",
        headers=user["headers"],
        json={"content": "n" * content_length}
    )

    assert response.status_code == expected_status    

def test_registration_response_data_minimization(client):
    response = client.post(
        "/register",
        json={
            "username": "response_test",
            "password": "local-test-password"
        }
    )

    assert response.status_code == 201
    assert set(response.json) == {"id"}    


def test_note_response_data_minimization(
    client, authenticated_user
):
    user = authenticated_user()

    response = client.post(
        "/notes",
        headers=user["headers"],
        json={"content": "Private note"}
    )

    assert response.status_code == 201

    assert set(response.json) == {
        "id",
        "content",
        "created_at"
    }    


def test_note_response_data_minimization(
    client, authenticated_user
):
    user = authenticated_user()

    response = client.post(
        "/notes",
        headers=user["headers"],
        json={"content": "Private note"}
    )

    assert response.status_code == 201

    assert set(response.json) == {
        "id",
        "content",
        "created_at"
    }    

@pytest.mark.parametrize("username,password", [
    ("u" * 2, "local-test-password"),
    ("u" * 81, "local-test-password"),
    ("alice", "p" * 11),
    ("alice", "p" * 129),
])
def test_login_rejects_invalid_credential_lengths(
    client, monkeypatch, username, password
):
    recorded = []

    monkeypatch.setattr(
        security_events.security_logger,
        "warning",
        recorded.append
    )

    response = client.post(
        "/login",
        json={
            "username": username,
            "password": password
        }
    )

    assert response.status_code == 401
    assert response.json == {
        "error": "Invalid credentials"
    }

    assert len(recorded) == 1

    event = json.loads(recorded[0])

    assert event["event"] == "auth.login_failed"
    assert event["reason"] == "invalid_request"
    assert event["service"] == "securenotes"
    assert "timestamp" in event
    assert username not in recorded[0]
    assert password not in recorded[0]    