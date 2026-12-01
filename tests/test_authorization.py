from app import create_app
from models import db


def test_users_cannot_access_each_others_notes():
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "JWT_SECRET_KEY": "test-only-key-not-for-production"
    })

    with app.app_context():
        db.create_all()

        with app.test_client() as client:
            headers = {}

            for username in ("alice", "bob"):
                credentials = {
                    "username": username,
                    "password": "local-test-password"
                }

                response = client.post("/register", json=credentials)
                assert response.status_code == 201

                response = client.post("/login", json=credentials)
                assert response.status_code == 200

                headers[username] = {
                    "Authorization": f"Bearer {response.json['access_token']}"
                }

            # Alice creates a note.
            response = client.post(
                "/notes",
                headers=headers["alice"],
                json={"content": "Alice's private note"}
            )
            assert response.status_code == 201
            note_id = response.json["id"]

            # Alice can retrieve her own note.
            response = client.get("/notes", headers=headers["alice"])
            assert any(n["id"] == note_id for n in response.json)

            # Bob cannot see Alice's note.
            response = client.get("/notes", headers=headers["bob"])
            assert all(n["id"] != note_id for n in response.json)

            # Bob cannot modify Alice's note.
            response = client.put(
                f"/notes/{note_id}",
                headers=headers["bob"],
                json={"content": "Unauthorized change"}
            )
            assert response.status_code == 404

            # Bob cannot delete Alice's note.
            response = client.delete(
                f"/notes/{note_id}",
                headers=headers["bob"]
            )
            assert response.status_code == 404

            # Alice can still delete her note.
            response = client.delete(
                f"/notes/{note_id}",
                headers=headers["alice"]
            )
            assert response.status_code == 204
