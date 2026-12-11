import os
import secrets
from uuid import uuid4

import pytest
import requests   

INTEGRATION_ACCOUNTS = {
    "owner": (
        "integration_owner",
        "INTEGRATION_OWNER_PASSWORD"
    ),
    "other": (
        "integration_other",
        "INTEGRATION_OTHER_PASSWORD"
    )
}

############################################################
# Configuration and test fixtures
############################################################


@pytest.fixture(scope="module")
def base_url():
    url = os.getenv("SECURENOTES_BASE_URL")

    if not url:
        pytest.fail("SECURENOTES_BASE_URL not configured")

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
def login(api):
    def authenticate(username, password):
        response = api(
            "POST", "/login",
            json={
                "username": username,
                "password": password
            }
        )

        assert response.status_code == 200

        return {
            "Authorization":
                f"Bearer {response.json()['access_token']}"
        }

    return authenticate


@pytest.fixture
def make_user(api, login):
    def create():
        username = f"integration_{uuid4().hex}"
        password = secrets.token_urlsafe(24)

        response = api(
            "POST", "/register",
            json={
                "username": username,
                "password": password
            }
        )

        assert response.status_code == 201

        return login(username, password)

    return create


@pytest.fixture
def get_authenticated_user(login):
    def authenticate(role="owner"):
        username, password_env = INTEGRATION_ACCOUNTS[role]

        password = os.getenv(password_env)

        if not password:
            pytest.fail(f"{password_env} not configured")

        return login(username, password)

    return authenticate


@pytest.fixture
def owner(get_authenticated_user):
    return get_authenticated_user("owner")


@pytest.fixture
def other(get_authenticated_user):
    return get_authenticated_user("other")


@pytest.fixture
def owned_note(api, owner):
    response = api(
        "POST",
        "/notes",
        headers=owner,
        json={"content": "AWS integration test"}
    )

    assert response.status_code == 201

    note_id = response.json()["id"]

    yield note_id

    response = api(
        "DELETE",
        f"/notes/{note_id}",
        headers=owner
    )

    assert response.status_code in (204,404)

    response = api("GET", "/notes", headers=owner)

    assert response.status_code == 200
    assert all(
        note["id"] != note_id
        for note in response.json()
    )