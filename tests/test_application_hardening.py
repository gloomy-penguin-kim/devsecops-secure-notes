import pytest
import app as app_module

from app import create_app
from models import db, User

from types import SimpleNamespace
from sqlalchemy.exc import IntegrityError
from app import is_duplicate_username


@pytest.mark.parametrize("secret", [
    "x",
    "short-secret",
    "x" * 31,
    " " * 32,
])
def test_weak_jwt_secret_rejected(secret):
    with pytest.raises(
        RuntimeError,
        match="JWT_SECRET_KEY must contain at least 32 bytes"
    ):
        create_app({
            "TESTING": True,
            "APP_ENV": "testing",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "JWT_SECRET_KEY": secret,
        })

def test_unknown_username_checks_password_hash(
    client, monkeypatch
):
    checked_hashes = []

    original = app_module.check_password_hash

    def tracked_check(password_hash, password):
        checked_hashes.append(password_hash)
        return original(password_hash, password)

    monkeypatch.setattr(
        app_module,
        "check_password_hash",
        tracked_check
    )

    response = client.post("/login", json={
        "username": "nonexistent_user",
        "password": "incorrect-password"
    })

    assert response.status_code == 401
    assert response.json == {
        "error": "Invalid credentials"
    }

    assert checked_hashes == [
        app_module.DUMMY_PASSWORD_HASH
    ]        

def test_duplicate_registration_recovers_transaction(client):
    credentials = {
        "username": "duplicate_test",
        "password": "local-test-password"
    }

    first = client.post("/register", json=credentials)
    duplicate = client.post("/register", json=credentials)

    assert first.status_code == 201
    assert duplicate.status_code == 409

    assert duplicate.json == {
        "error": "Username unavailable"
    }

    assert User.query.filter_by(
        username="duplicate_test"
    ).count() == 1

    # Verify that a subsequent write can still succeed.
    subsequent = client.post("/register", json={
        "username": "another_user",
        "password": "another-test-password"
    })

    assert subsequent.status_code == 201    

from sqlalchemy.exc import IntegrityError


def test_unrelated_integrity_error_is_not_duplicate(
    client, monkeypatch
):
    def fail_commit():
        raise IntegrityError(
            "INSERT INTO users",
            {},
            Exception("Unrelated integrity violation")
        )

    with monkeypatch.context() as patch:
        patch.setattr(db.session, "commit", fail_commit)

        response = client.post("/register", json={
            "username": "integrity_error_test",
            "password": "local-test-password"
        })

    assert response.status_code == 500
    assert response.json["error"] == "Internal Server Error"

    assert "Unrelated integrity violation" not in (
        response.get_data(as_text=True)
    )    

@pytest.mark.parametrize(
    "sqlstate,table_name,constraint_name,expected",
    [
        # Correct username uniqueness violation
        ("23505", "users", "users_username_key", True),

        # Primary key violation
        ("23505", "users", "users_pkey", False),

        # Different table
        ("23505", "notes", "notes_pkey", False),

        # Incorrect table with matching constraint name
        ("23505", "notes", "users_username_key", False),

        # NOT NULL violation
        ("23502", "users", "users_username_key", False),

        # Foreign key violation
        ("23503", "users", "users_username_key", False),

        # Missing diagnostic attributes
        ("23505", None, None, False),
    ]
)


def test_postgres_duplicate_username_classification(
    sqlstate, table_name, constraint_name, expected
):
    original = SimpleNamespace(
        sqlstate=sqlstate,
        diag=SimpleNamespace(
            table_name=table_name,
            constraint_name=constraint_name
        )
    )

    error = IntegrityError(
        "INSERT INTO users",
        {},
        original
    )

    assert is_duplicate_username(error) is expected

def test_postgres_missing_diagnostic():
    original = SimpleNamespace(sqlstate="23505")

    error = IntegrityError(
        "INSERT INTO users",
        {},
        original
    )

    assert is_duplicate_username(error) is False    