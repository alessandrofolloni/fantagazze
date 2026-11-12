from datetime import timedelta

import pytest

from app import create_app
from app.config import TestConfig
from app.models import db, utcnow
from fixtures import seed


@pytest.fixture
def app():
    app = create_app(TestConfig)
    with app.app_context():
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def register(client, email, name="Utente", password="password123"):
    res = client.post("/api/auth/register", json={"email": email, "name": name, "password": password,
                                                   "accept_privacy": True})
    assert res.status_code == 201, res.json
    return {"Authorization": f"Bearer {res.json['token']}"}


@pytest.fixture
def admin(client):
    return register(client, "admin@test.it", "Admin")


@pytest.fixture
def seeded(app):
    seed()


def future(hours=24):
    return (utcnow() + timedelta(hours=hours)).isoformat() + "Z"
