
from datetime import timedelta 
import importlib
import json
import os
import pytest

from flask_jwt_extended import create_access_token 

from sqlalchemy import inspect  
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from app import create_app
from models import db, Note

import security_events 

from uuid import uuid4 


def test_create_app_without_test_config(monkeypatch):
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret")

    app = create_app()

    assert app.config["APP_ENV"] == "testing"
    assert app.config["SQLALCHEMY_DATABASE_URI"] == "sqlite:///:memory:"
    assert app.config["JWT_SECRET_KEY"] == "test-only-secret" 


def test_missing_jwt_secret(monkeypatch):
    # Ensure the database configuration is valid.
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")

    # Remove the JWT secret from the environment.
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)

    with pytest.raises(
        RuntimeError,
        match="JWT_SECRET_KEY is required"
    ):
        create_app()


def test_missing_sqlalchemy_database_uri(monkeypatch):
    # Ensure the database configuration is valid.
    monkeypatch.setenv("APP_ENV", "testing") 
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(
        RuntimeError,
        match="DATABASE_URL is required"
    ):
        create_app()


@pytest.mark.parametrize("environment", [
    "staging",
    "debug",
    "not-a-valid-environment",
    "test",
    "",
])
def test_invalid_environment(monkeypatch, environment):
    monkeypatch.setenv("APP_ENV", environment)

    with pytest.raises(ValueError, match="Unknown APP_ENV"):
        create_app()


def test_database_commit_failure(client, authenticated_user, monkeypatch):
    user = authenticated_user()

    def fail_commit():
        raise OperationalError(
            "INSERT INTO notes",
            {},
            Exception("Simulated database connection failure")
        )

    # Temporarily replace commit with our failing function.
    with monkeypatch.context() as patch:
        patch.setattr(db.session, "commit", fail_commit)

        response = client.post(
            "/notes",
            headers=user["headers"],
            json={"content": "This note should not be saved"}
        )

    # Verify Flask handled the failure safely.
    assert response.status_code == 503
    assert response.json["error"] == "Service Unavailable"

    assert "Simulated database connection failure" not in (
        response.get_data(as_text=True)
    )        


def test_duplicate_usernames(client, authenticated_user): 
    
    user = authenticated_user()

    assert user["response"].status_code == 200

    response = client.post(
        "/register", 
        json={
            "username": user["username"],
            "password": user["password"]
        }
    )

    assert response.status_code == 409 
    assert response.json["error"] == "Username unavailable"  


def test_database_error(client, authenticated_user, monkeypatch): 
    user = authenticated_user()
 
    def failed_commit():
        raise SQLAlchemyError("Sensitive database details")
 
    with monkeypatch.context() as patch:
        patch.setattr(db.session, "commit", failed_commit)

        response = client.post(
            "/notes",
            headers=user["headers"],
            json={"content": "My test note"}
        )
 
    assert response.status_code == 500

    assert response.json == {
        "error": "Internal Server Error",
        "message": "A database operation could not be completed."
    }
 
    assert "Sensitive database details" not in (
        response.get_data(as_text=True)
    )
 
    assert db.session.query(Note).count() == 0


def test_handle_http_error_404(client):    
    response = client.get(
        "/i-dont-exist" 
    ) 
    assert response.status_code == 404  
    assert response.json["error"] == "Not Found"


def test_handle_http_error_422(client, authenticated_user): 
    
    user = authenticated_user() 

    token = user["access_token"]

    header, payload, signature = token.split(".")

    replacement = "A" if signature[0] != "A" else "B"
    signature = replacement + signature[1:]

    tampered_token = f"{header}.{payload}.{signature}"  

    response = client.get(
        "/notes",
        headers={"Authorization": f"Bearer {tampered_token}"}
    )
 
    assert response.status_code == 422
    assert response.json["error"] ==  "invalid_token" 

def test_incorrect_password(client, authenticated_user, monkeypatch):
    recorded = []
    monkeypatch.setattr(
        security_events.security_logger,
        "warning",
        recorded.append
    )

    alice = authenticated_user()

    wrong_password = alice["password"] + "."

    response = client.post(
        "/login",
        json={
            "username": alice["username"],
            "password": wrong_password
        }
    )

    assert response.status_code == 401
    assert response.json == {
        "error": "Invalid credentials"
    }

    assert len(recorded) == 1

    event = json.loads(recorded[0])

    assert event["event"] == "auth.login_failed"
    assert event["reason"] == "invalid_credentials"

    assert alice["username"] not in recorded[0]
    assert alice["password"] not in recorded[0]
    assert wrong_password not in recorded[0]


def test_unauthorized_update(client, authenticated_user):

    alice = authenticated_user() 
    bob = authenticated_user() 

    content = uuid4().hex[:12]

    note = client.post(
        "/notes",
        headers=alice["headers"],
        json={ "content" : content }
    )
    assert note.status_code == 201 
    assert "id" in note.json 

    note_id = note.json["id"] 
    assert isinstance(note_id, int)

    alice_notes_before = client.get(
        "/notes",
        headers=alice["headers"]
    )
    assert alice_notes_before.status_code == 200
    assert len(alice_notes_before.json) == 1 
    assert alice_notes_before.json[0]["content"] == content 

    response = client.put(
        f"/notes/{note_id}",
        headers=bob["headers"],
        json={ "content" : "bob's content" } 
    )
    assert response.status_code == 404 
    assert response.json["error"]== "Not Found" 

    alice_notes_after = client.get(
        "/notes",
        headers=alice["headers"]
    )
    assert alice_notes_after.status_code == 200
    assert len(alice_notes_after.json) == 1 
    assert alice_notes_before.json == alice_notes_after.json 
    assert alice_notes_after.json[0]["content"] == content 


def test_register_malformed_json(client): 

    response = client.post(
        "/register", 
        json={ "testing": "yes, please" }
    )
    assert response.status_code == 400
    assert response.json == { "error": "Invalid username" }

    response = client.post(
        "/register", 
        json={ "username": "yes, please" }
    )
    assert response.status_code == 400
    assert response.json == { "error": "Invalid password" } 

    response = client.post(
        "/register", 
        json=123
    )
    assert response.status_code == 400
    assert response.json == { "error": "Invalid JSON" }  


def test_login_malformed_json(client, authenticated_user, monkeypatch):
    recorded = []
    monkeypatch.setattr(security_events.security_logger, "warning", recorded.append) 

    user = authenticated_user()  

    response = client.post(
        "/login", 
        json={
            "username": user["username"]
        }
    )  
    assert response.status_code == 401
    assert response.json["error"] == "Invalid credentials" 

    assert len(recorded) == 1
    event = json.loads(recorded[0])
    assert event["event"] == "auth.login_failed"
    assert event["reason"] == "invalid_request"
    assert event["service"] == "securenotes"
    assert "timestamp" in event 

    response = client.post(
        "/login", 
        json={ "missing": "gnissim" }
    )  
    assert response.status_code == 401
    assert response.json["error"] == "Invalid credentials"  
    assert len(recorded) == 2
    event = json.loads(recorded[1])
    assert event["event"] == "auth.login_failed"
    assert event["reason"] == "invalid_request"
    assert event["service"] == "securenotes"
    assert "timestamp" in event 

    response = client.post(
        "/login", 
        json={ }
    )  
    assert response.status_code == 401
    assert response.json["error"] == "Invalid credentials"   
    assert len(recorded) == 3
    event = json.loads(recorded[2])
    assert event["event"] == "auth.login_failed"
    assert event["reason"] == "invalid_request"
    assert event["service"] == "securenotes"
    assert "timestamp" in event 

    response = client.post(
        "/login", 
        json=123
    )  
    assert response.status_code == 400
    assert response.json == { "error": "Invalid JSON" }  


def test_notes_malformed_json(client, authenticated_user):

    user = authenticated_user() 

    response = client.post(
        "/notes", 
        headers=user["headers"],
        json={ "content": "just a tiny little test." } 
    )
    assert response.status_code == 201

    response = client.post(
        "/notes", 
        headers=user["headers"],
        json={ } 
    )
    assert response.status_code == 400
    assert response.json["error"] == "Invalid content" 

    response = client.post(
        "/notes", 
        headers=user["headers"],
        json=123
    )
    assert response.status_code == 400
    assert response.json["error"] == "Invalid JSON" 

    response = client.post(
        "/notes", 
        headers=user["headers"],
        json={ "not content" : "not content"}
    )
    assert response.status_code == 400
    assert response.json["error"] == "Invalid content"


def test_update_note_invalid_json(client, authenticated_user):
    user = authenticated_user()

    # First create a valid note.
    created = client.post(
        "/notes",
        headers=user["headers"],
        json={"content": "Original content"}
    )

    assert created.status_code == 201
    note_id = created.json["id"]

    # Now attempt to update it with invalid JSON.
    response = client.put(
        f"/notes/{note_id}",
        headers=user["headers"],
        json=123
    )

    assert response.status_code == 400
    assert response.json == {
        "error": "Invalid JSON"
    }

    # Verify the original note remains unchanged.
    notes = client.get(
        "/notes",
        headers=user["headers"]
    )

    assert notes.status_code == 200
    assert notes.json[0]["content"] == "Original content"     


@pytest.mark.parametrize(
    "method,path,json_body",
    [
        ("get", "/notes", None),
        ("post", "/notes", {"content": "Private"}),
        ("put", "/notes/1", {"content": "Unauthorized edit"}),
        ("delete", "/notes/1", None),
        ("delete", "/logout", None),
    ],
)
def test_token_expiration(
    client, 
    authenticated_user, 
    method, path, json_body
    ):

    user = authenticated_user()
 
    expired_token = create_access_token(
        identity=str(user["id"]),
        expires_delta=timedelta(seconds=-86400)
    ) 

    response = getattr(client, method)(
        path, 
        headers={
            "Authorization": f"Bearer {expired_token}"
        }, 
        json=json_body
    )
    assert response.status_code == 401
    assert response.json["error"] == "token_expired"


def test_init_db(app): 
    db.drop_all()

    assert inspect(db.engine).get_table_names() == []
 
    runner = app.test_cli_runner()
    result = runner.invoke(args=["init-db"])
 
    assert result.exit_code == 0
    assert "Database initialized" in result.output
 
    tables = inspect(db.engine).get_table_names()

    assert "users" in tables
    assert "notes" in tables
    assert "revoked_tokens" in tables

 
def test_unexpected_error_handler(app, client, monkeypatch):

    # Simulate an unexpected application exception.
    def broken_health():
        raise RuntimeError("Sensitive internal error details")

    # Temporarily replace the /health view function.
    monkeypatch.setitem(
        app.view_functions,
        "health",
        broken_health
    )

    # Call the endpoint normally.
    response = client.get("/health")

    # Verify the generic error handler was used.
    assert response.status_code == 500

    assert response.json == {
        "error": "Internal Server Error",
        "message": "An unexpected server error occurred."
    }

    # Internal exception details should not reach the client.
    assert "Sensitive internal error details" not in (
        response.get_data(as_text=True)
    )


@pytest.mark.parametrize(
    "method,path,json_body",
    [
        ("get", "/notes", None),
        ("post", "/notes", {"content": "Private"}),
        ("put", "/notes/1", {"content": "Unauthorized edit"}),
        ("delete", "/notes/1", None),
        ("delete", "/logout", None),
    ],
)
def test_revoked_token(
    client, 
    authenticated_user, 
    method, path, json_body,
    monkeypatch
):
    recorded = []
    monkeypatch.setattr(
        security_events.security_logger,
        "warning",
        recorded.append
    ) 

    user = authenticated_user() 

    client.delete(
        "/logout",
        headers=user["headers"]
    )

    response = getattr(client, method)(
        path, 
        headers=user['headers'],
        json=json_body
    )
    assert response.status_code == 401
    assert response.json["error"] == "token_revoked"


@pytest.mark.parametrize(
    "method,path,json_body",
    [
        ("get", "/notes", None),
        ("post", "/notes", {"content": "Private"}),
        ("put", "/notes/1", {"content": "Unauthorized edit"}),
        ("delete", "/notes/1", None),
        ("delete", "/logout", None),
    ],
)
def test_unauthorized(
    client,  
    method, path, json_body,
    monkeypatch
):
    recorded = []
    monkeypatch.setattr(
        security_events.security_logger,
        "warning",
        recorded.append
    ) 
    response = getattr(client, method)(path, json=json_body)

    assert response.status_code == 401
    assert response.json["error"] == "authentication_required"
 

def test_security_logger_does_not_duplicate_handlers():
    logger = security_events.security_logger

    # The module should have configured its handler already.
    handlers_before = list(logger.handlers)
    assert len(handlers_before) > 0

    # Reload the module to execute its setup code again.
    importlib.reload(security_events)

    # No additional handlers should have been attached.
    assert logger.handlers == handlers_before