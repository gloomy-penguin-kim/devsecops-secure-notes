import pytest

from app import create_app, limiter
from models import db


@pytest.fixture
def app():
    app = create_app({
        "TESTING": True,
        "APP_ENV": "testing",
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "JWT_SECRET_KEY": "test-only-key-not-for-production",
        "RATELIMIT_STORAGE_URI": "memory://",
    })

    with app.app_context():
        db.create_all()
        limiter.reset()

        yield app

        db.session.remove()
        db.drop_all()
        limiter.reset()


@pytest.fixture
def client(app):
    with app.test_client() as test_client:
        yield test_client







