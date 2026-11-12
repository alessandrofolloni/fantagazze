"""Difese contro chi prova a forzare l'app da fuori."""
from conftest import register

from app import security


def test_security_headers(client):
    res = client.get("/api/health")
    assert res.headers["X-Frame-Options"] == "DENY"
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert "script-src 'self'" in res.headers["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in res.headers["Content-Security-Policy"]


def test_login_attempts_are_limited(client, app):
    app.config["RATE_LIMIT"] = True
    security.reset()
    register(client, "mario@test.it", password="password123")
    for _ in range(10):
        assert client.post("/api/auth/login", json={"email": "mario@test.it", "password": "sbagliata"}).status_code == 401
    # dopo 10 prove sbagliate si aspetta, anche con la password giusta
    res = client.post("/api/auth/login", json={"email": "mario@test.it", "password": "password123"})
    assert res.status_code == 429
    # un'altra email dallo stesso indirizzo resta libera
    assert client.post("/api/auth/login", json={"email": "luigi@test.it", "password": "x"}).status_code == 401
    security.reset()


def test_registrations_are_limited(client, app):
    app.config["RATE_LIMIT"] = True
    security.reset()
    for i in range(5):
        register(client, f"u{i}@test.it")
    res = client.post("/api/auth/register", json={"email": "u9@test.it", "name": "Nove", "password": "password123"})
    assert res.status_code == 429
    security.reset()


def test_too_big_requests_are_refused(client, admin, seeded):
    res = client.post("/api/admin/players/1/photo", headers=admin, json={"image": "x" * (11 * 1024 * 1024)})
    assert res.status_code == 413


def test_tampered_tokens_and_media_paths(client, admin):
    import jwt
    token = jwt.encode({"sub": "1"}, "chiave-sbagliata", algorithm="HS256")
    assert client.get("/api/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    none_alg = jwt.encode({"sub": "1"}, "", algorithm="none") if hasattr(jwt, "encode") else ""
    assert client.get("/api/me", headers={"Authorization": f"Bearer {none_alg}"}).status_code == 401
    # dai file caricati non si esce: niente database o chiavi
    for path in ("/media/avatars/../../fanta.db", "/media/../.env", "/media/jerseys/%2e%2e/%2e%2e/.env", "/media/photos/x.png"):
        assert client.get(path).status_code == 404, path
