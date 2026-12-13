import json

import security_events 


def test_failed_login_emits_safe_json_event(monkeypatch, client):
    recorded = []
    monkeypatch.setattr(security_events.security_logger, "warning", recorded.append)
 
    response = client.post("/login", json={
        "username": "somebody",
        "password": "top-secret-test-password",
    })

    assert response.status_code == 401
    assert len(recorded) == 1
    event = json.loads(recorded[0])
    assert event["event"] == "auth.login_failed"
    assert event["reason"] == "invalid_credentials"
    assert event["service"] == "securenotes"
    assert "timestamp" in event
    assert "top-secret-test-password" not in recorded[0]
    assert "somebody" not in recorded[0]


def test_malformed_login_emits_safe_json_event(monkeypatch, client):
    recorded = []
    monkeypatch.setattr(security_events.security_logger, "warning", recorded.append)

    response = client.post("/login", json={"username": 42, "password": None})

    assert response.status_code == 401
    assert len(recorded) == 1
    assert json.loads(recorded[0])["reason"] == "invalid_request"

def test_logout_emits_security_event(
    client, authenticated_user, monkeypatch
):
    user = authenticated_user()
    recorded = []

    monkeypatch.setattr(
        security_events.security_logger,
        "warning",
        recorded.append
    )

    response = client.delete(
        "/logout",
        headers=user["headers"]
    )

    assert response.status_code == 200
    assert len(recorded) == 1

    event = json.loads(recorded[0])

    assert event["event"] == "auth.logout"
    assert event["reason"] == "token_revoked"
    assert user["access_token"] not in recorded[0]


def test_denied_update_emits_security_event(
    client, authenticated_user, monkeypatch
):
    owner = authenticated_user()
    other = authenticated_user()

    created = client.post(
        "/notes",
        headers=owner["headers"],
        json={"content": "Sensitive test content"}
    )

    assert created.status_code == 201
    note_id = created.json["id"]

    recorded = []

    monkeypatch.setattr(
        security_events.security_logger,
        "warning",
        recorded.append
    )

    response = client.put(
        f"/notes/{note_id}",
        headers=other["headers"],
        json={"content": "Unauthorized update"}
    )

    assert response.status_code == 404
    assert len(recorded) == 1

    event = json.loads(recorded[0])

    assert event["event"] == "authz.note_denied"
    assert event["reason"] == "resource_unavailable"

    assert "Sensitive test content" not in recorded[0]
    assert other["access_token"] not in recorded[0]    

def test_denied_update_emits_security_event(
    client, authenticated_user, monkeypatch
):
    owner = authenticated_user()
    other = authenticated_user()

    created = client.post(
        "/notes",
        headers=owner["headers"],
        json={"content": "Sensitive test content"}
    )

    assert created.status_code == 201
    note_id = created.json["id"]

    recorded = []

    monkeypatch.setattr(
        security_events.security_logger,
        "warning",
        recorded.append
    )

    response = client.put(
        f"/notes/{note_id}",
        headers=other["headers"],
        json={"content": "Unauthorized update"}
    )

    assert response.status_code == 404
    assert len(recorded) == 1

    event = json.loads(recorded[0])

    assert event["event"] == "authz.note_denied"
    assert event["reason"] == "resource_unavailable"

    assert "Sensitive test content" not in recorded[0]
    assert other["access_token"] not in recorded[0]    