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


def test_logout_revokes_token(api, owner):
    response = api("GET", "/notes", headers=owner)
    assert response.status_code == 200

    response = api("DELETE", "/logout", headers=owner)
    assert response.status_code == 200

    response = api("GET", "/notes", headers=owner)
    assert response.status_code == 401
    assert response.json()["error"] == "token_revoked"
    

############################################################
# Full CRUD and BOLA Intgegration
############################################################

def test_note_lifecycle_and_ownership(api, owner, other):  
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

 