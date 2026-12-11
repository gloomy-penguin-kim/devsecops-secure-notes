import pytest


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
def test_protected_endpoints_require_jwt(client, method, path, json_body):
    response = getattr(client, method)(path, json=json_body)
    assert response.status_code == 401


def test_security_headers_on_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Cross-Origin-Resource-Policy"] == "same-origin"
    assert "no-store" in response.headers["Cache-Control"]


@pytest.mark.parametrize(
    "credentials",
    [
        {"username": "ab", "password": "longenoughpassword"},
        {"username": "alice", "password": "short"},
        {"username": 123, "password": "longenoughpassword"},
        {"username": "alice", "password": None},
    ],
)
def test_registration_rejects_bad_credentials(client, credentials):
    response = client.post("/register", json=credentials)
    assert response.status_code == 400


def _authenticated_headers(client):
    credentials = {"username": "security_requirements", "password": "test-only-password"}
    registered = client.post("/register", json=credentials)
    assert registered.status_code == 201
    logged_in = client.post("/login", json=credentials)
    assert logged_in.status_code == 200
    return {"Authorization": f"Bearer {logged_in.json['access_token']}"}


@pytest.mark.parametrize("content", [None, "", "  ", 123, "x" * 5001])
def test_note_creation_rejects_invalid_content(client, content):
    headers = _authenticated_headers(client)
    response = client.post("/notes", headers=headers, json={"content": content})
    assert response.status_code == 400


@pytest.mark.parametrize("content", [None, "", "  ", 123, "x" * 5001])
def test_note_update_rejects_invalid_content(client, content):
    headers = _authenticated_headers(client)
    created = client.post("/notes", headers=headers, json={"content": "Valid initial note"})
    assert created.status_code == 201
    response = client.put(
        f"/notes/{created.json['id']}",
        headers=headers,
        json={"content": content},
    )
    assert response.status_code == 400
