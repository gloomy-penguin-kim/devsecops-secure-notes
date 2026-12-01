"""Security-event tests. Place in tests/test_security_logging.py."""

import json

import security_events
from app import create_app
from models import db


def test_failed_login_emits_safe_json_event(monkeypatch):
    recorded = []
    monkeypatch.setattr(security_events.security_logger, "warning", recorded.append)

    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "JWT_SECRET_KEY": "test-only-key-not-for-production",
    })

    with app.app_context():
        db.create_all()
        with app.test_client() as client:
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


def test_malformed_login_emits_safe_json_event(monkeypatch):
    recorded = []
    monkeypatch.setattr(security_events.security_logger, "warning", recorded.append)

    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "JWT_SECRET_KEY": "test-only-key-not-for-production",
    })

    with app.app_context():
        db.create_all()
        with app.test_client() as client:
            response = client.post("/login", json={"username": 42, "password": None})

    assert response.status_code == 401
    assert len(recorded) == 1
    assert json.loads(recorded[0])["reason"] == "invalid_request"
