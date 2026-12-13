import pytest

from app import create_app, limiter
from models import db

from uuid import uuid4
from secrets import token_hex


@pytest.fixture
def app():
    app = create_app({
        "TESTING": True,
        "APP_ENV": "testing",
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "JWT_SECRET_KEY": token_hex(32),
        "RATELIMIT_STORAGE_URI": "memory://",
    })

    with app.app_context():
        db.create_all()
        limiter.reset()

        try:
            yield app
        finally:
            db.session.remove()
            db.drop_all()
            db.session.remove()
            db.engine.dispose()
            limiter.reset()


@pytest.fixture
def client(app):
    with app.test_client() as test_client:
        yield test_client 


@pytest.fixture()
def authenticated_user(client):
    def _authenticated_user(username="", password=""):

        user_uuid = uuid4().hex[:12]

        username = username or f"user_{user_uuid}"
        password = password or user_uuid 

        credentials = {
            "username": username,
            "password": password
        }

        response = client.post("/register", json=credentials)
        user_id = response.json["id"]

        response = client.post("/login", json=credentials)
        access_token = response.json['access_token']

        return {
            "id": user_id, 
            "username": username, 
            "password": password, 
            "headers": { 
                "Authorization": f"Bearer {access_token}"
            },
            "access_token": access_token,
            "response": response
        }
    return _authenticated_user



