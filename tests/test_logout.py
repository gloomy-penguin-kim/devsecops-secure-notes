from datetime import timedelta
from flask_jwt_extended import create_access_token

def test_read_notes_with_jwt(client): 
    credentials = {
        "username": "test_read_notes_with_jwt",
        "password": "local-test-password"
    }

    response = client.post("/register", json=credentials)
    assert response.status_code == 201

    response = client.post("/login", json=credentials)
    assert response.status_code == 200

    headers = {
        "Authorization": f"Bearer {response.json['access_token']}"
    } 

    response = client.get(
        "/notes",
        headers=headers 
    )
    assert response.status_code == 200


def test_read_notes_with_jwt_422(client): 
    credentials = {
        "username": "test_read_notes_with_jwt_422",
        "password": "local-test-password"
    }

    response = client.post("/register", json=credentials)
    assert response.status_code == 201

    response = client.post("/login", json=credentials)
    assert response.status_code == 200

    token = response.json["access_token"]

    header, payload, signature = token.split(".")

    replacement = "A" if signature[0] != "A" else "B"
    signature = replacement + signature[1:]

    tampered_token = f"{header}.{payload}.{signature}"

    headers = {
        "Authorization": f"Bearer {tampered_token}"
    }

    response = client.get(
        "/notes",
        headers=headers 
    )
    assert response.status_code == 422   


def test_logout(client): 
    credentials = {
        "username": "test_logout",
        "password": "local-test-password"
    }

    response = client.post("/register", json=credentials)
    assert response.status_code == 201


    response = client.post("/login", json=credentials)
    assert response.status_code == 200

    headers = {
        "Authorization": f"Bearer {response.json['access_token']}"
    } 

    response = client.get(
        "/notes",
        headers=headers 
    )
    assert response.status_code == 200
  
    response = client.delete(
        "/logout",
        headers=headers
    )
    assert response.status_code == 200 

    response = client.get(
        "/notes",
        headers=headers 
    )
    assert response.status_code == 401



def test_login_after_logout(client):
    credentials = {
        "username": "test_login_after_logout",
        "password": "local-test-password"
    }

    response = client.post("/register", json=credentials)
    assert response.status_code == 201

    # First login
    response = client.post("/login", json=credentials)
    assert response.status_code == 200

    token1 = response.json["access_token"]
    headers1 = {"Authorization": f"Bearer {token1}"}

    assert client.get("/notes", headers=headers1).status_code == 200

    # Logout revokes the first token
    response = client.delete("/logout", headers=headers1)
    assert response.status_code == 200

    assert client.get("/notes", headers=headers1).status_code == 401

    # Logging in again creates an independent token
    response = client.post("/login", json=credentials)
    assert response.status_code == 200

    token2 = response.json["access_token"]
    headers2 = {"Authorization": f"Bearer {token2}"}

    assert token1 != token2
    assert client.get("/notes", headers=headers2).status_code == 200


def test_logout_without_jwt(client): 

    response = client.delete(
        "/logout",
        headers={} 
    )
    assert response.status_code == 401


def test_using_revoked_jwt(client): 
    credentials = {
        "username": "test_using_revoked_jwt",
        "password": "local-test-password"
    }

    response = client.post("/register", json=credentials)
    assert response.status_code == 201
 
    response = client.post("/login", json=credentials)
    assert response.status_code == 200

    headers = {
        "Authorization": f"Bearer {response.json['access_token']}"
    } 

    response = client.get(
        "/notes",
        headers=headers 
    )
    assert response.status_code == 200

    response = client.delete(
        "/logout",
        headers=headers
    )
    assert response.status_code == 200

    response = client.get(
        "/notes",
        headers=headers 
    )
    assert response.status_code == 401


def test_expired_jwt(client):
    with client.application.app_context():
        token = create_access_token(
            identity="1",
            expires_delta=timedelta(seconds=-1)
        )

    response = client.get(
        "/notes",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 401    


def test_logout_revokes_only_current_token(client): 
    credentials = {
        "username": "test_logout_revokes_only_current_token",
        "password": "local-test-password"
    }

    response = client.post("/register", json=credentials)
    assert response.status_code == 201
 
    response = client.post("/login", json=credentials)
    assert response.status_code == 200

    headers1 = {
        "Authorization": f"Bearer {response.json['access_token']}"
    } 

    response = client.get("/notes", headers=headers1)
    assert response.status_code == 200
 
    response = client.post("/login", json=credentials)
    assert response.status_code == 200

    headers2= {
        "Authorization": f"Bearer {response.json['access_token']}"
    } 

    assert headers1 != headers2

    response = client.get("/notes", headers=headers2)
    assert response.status_code == 200

    # logout with the first JWT header 
    response = client.delete("/logout", headers=headers1)
    assert response.status_code == 200 

    # verify that hearders1 was actually logeed out 
    response = client.get("/notes", headers=headers1)
    assert response.status_code == 401

    # second login JWT still works
    response = client.get("/notes", headers=headers2)
    assert response.status_code == 200


