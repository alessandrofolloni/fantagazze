"""Password dimenticata, cambio password, esci ovunque, informativa privacy, copie del database, chiave segreta."""
import re
from datetime import timedelta

import pytest
from conftest import register

from app import mailer, privacy, security
from app.config import TestConfig
from app.models import PasswordReset, User, db, utcnow


@pytest.fixture
def outbox(monkeypatch, app):
    """Le email non partono davvero: restano qui."""
    sent = []
    monkeypatch.setattr(mailer, "enabled_for_users", lambda: True)
    monkeypatch.setattr(mailer, "send", lambda to, subject, body, reply_to=None, html=None: sent.append((to, subject, body, html)) or True)
    return sent


def _token(outbox):
    return re.search(r"token=([\w-]+)", outbox[-1][2]).group(1)


def test_forgot_password_flow(client, outbox):
    old = register(client, "mario@test.it")
    assert client.post("/api/auth/forgot", json={"email": "mario@test.it"}).status_code == 200
    assert outbox[-1][0] == "mario@test.it" and "https://fanta.test/reimposta?token=" in outbox[-1][2]
    token = _token(outbox)
    html = outbox[-1][3]  # versione grafica: fascia col nome, pulsante con il link, nota in fondo
    assert "Nuova password" in html and f"token={token}" in html and "<a href=" in html and "ignora questa email" in html
    # nel database c'è solo l'impronta del codice
    assert not PasswordReset.query.filter_by(token_hash=token).count()
    assert client.post("/api/auth/reset", json={"token": token, "password": "corta"}).status_code == 400
    assert client.post("/api/auth/reset", json={"token": token, "password": "nuovapassword1"}).status_code == 200
    # il codice vale una volta sola; la vecchia password e il vecchio accesso non valgono più
    assert client.post("/api/auth/reset", json={"token": token, "password": "altrapassword1"}).status_code == 400
    assert client.post("/api/auth/login", json={"email": "mario@test.it", "password": "password123"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "mario@test.it", "password": "nuovapassword1"}).status_code == 200
    assert client.get("/api/me", headers=old).status_code == 401


def test_forgot_password_does_not_reveal_who_is_registered(client, outbox):
    register(client, "mario@test.it")
    known = client.post("/api/auth/forgot", json={"email": "mario@test.it"})
    unknown = client.post("/api/auth/forgot", json={"email": "nessuno@test.it"})
    assert known.status_code == unknown.status_code == 200 and known.json == unknown.json
    assert len(outbox) == 1  # all'email sconosciuta non si scrive


def test_reset_link_expires_and_only_the_last_one_counts(client, outbox):
    register(client, "mario@test.it")
    client.post("/api/auth/forgot", json={"email": "mario@test.it"})
    first = _token(outbox)
    client.post("/api/auth/forgot", json={"email": "mario@test.it"})
    second = _token(outbox)
    assert client.post("/api/auth/reset", json={"token": first, "password": "nuovapassword1"}).status_code == 400
    PasswordReset.query.update({PasswordReset.expires_at: utcnow() - timedelta(minutes=1)})
    db.session.commit()
    assert client.post("/api/auth/reset", json={"token": second, "password": "nuovapassword1"}).status_code == 400


def test_forgot_password_is_limited(client, app, outbox):
    app.config["RATE_LIMIT"] = True
    security.reset()
    register(client, "mario@test.it")
    codes = [client.post("/api/auth/forgot", json={"email": "mario@test.it"}).status_code for _ in range(5)]
    assert codes[:3] == [200, 200, 200] and codes[3] == 429
    security.reset()


def test_change_password_and_logout_everywhere(client):
    headers = register(client, "mario@test.it")
    other = client.post("/api/auth/login", json={"email": "mario@test.it", "password": "password123"}).json["token"]
    res = client.post("/api/auth/password", headers=headers, json={"current": "password123", "new": "nuovapassword1"})
    assert res.status_code == 200
    new = {"Authorization": "Bearer " + res.json["token"]}
    assert client.get("/api/me", headers=new).status_code == 200  # questo dispositivo resta dentro
    assert client.get("/api/me", headers=headers).status_code == 401  # gli altri no
    assert client.get("/api/me", headers={"Authorization": "Bearer " + other}).status_code == 401
    res = client.post("/api/auth/logout-all", headers=new)
    assert client.get("/api/me", headers=new).status_code == 401
    assert client.get("/api/me", headers={"Authorization": "Bearer " + res.json["token"]}).status_code == 200


def test_registration_needs_the_privacy_notice(client):
    body = {"email": "mario@test.it", "name": "Mario", "password": "password123"}
    assert client.post("/api/auth/register", json=body).status_code == 400
    assert client.post("/api/auth/register", json={**body, "accept_privacy": True}).status_code == 201
    acc = User.query.filter_by(email="mario@test.it").one()
    assert acc.privacy_accepted_at and acc.privacy_version == privacy.PRIVACY_VERSION


def test_privacy_page_lists_only_services_really_on(client, app):
    facts = client.get("/api/auth/privacy").json
    names = " ".join(p["name"] for p in facts["processors"])
    assert "Anthropic" not in names and "Apple" not in names and not facts["configured"]
    assert facts["reset"] is False  # senza posta il link per la nuova password non si mostra
    app.config.update(ANTHROPIC_API_KEY="x", PRIVACY_NAME="Società Prova", PRIVACY_EMAIL="privacy@prova.it")
    facts = client.get("/api/auth/privacy").json
    assert "Anthropic" in " ".join(p["name"] for p in facts["processors"]) and facts["configured"]


def test_export_my_data_and_delete_account(client):
    headers = register(client, "mario@test.it", "Mario")
    data = client.get("/api/auth/export", headers=headers).json
    assert data["account"]["email"] == "mario@test.it"
    assert client.delete("/api/auth/account", headers=headers, json={"password": "sbagliata"}).status_code == 400
    assert client.delete("/api/auth/account", headers=headers, json={"password": "password123"}).status_code == 200
    assert User.query.filter_by(email="mario@test.it").count() == 0
    assert client.get("/api/me", headers=headers).status_code == 401


def test_weak_secret_key_stops_the_app():
    from app import create_app

    class Short(TestConfig):
        TESTING = False
        SECRET_KEY = "troppo-corta"

    with pytest.raises(RuntimeError, match="troppo corta"):
        create_app(Short)


def test_database_backup_keeps_only_the_latest(tmp_path):
    import sqlite3

    from app import create_app
    from app.backup import backup_database
    from app.models import Player

    class OnDisk(TestConfig):
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'vero.db'}"

    app = create_app(OnDisk)
    with app.app_context():
        db.create_all()
        db.session.add(Player(name="Marco", number=1, role="P"))
        db.session.commit()
        folder = tmp_path / "copie"
        folder.mkdir()
        for n in range(3):
            (folder / f"fanta-2020010{n}-000000.db").write_bytes(b"vecchia")
        path, removed = backup_database(str(folder), keep=2)
        assert removed == 2 and len(list(folder.glob("fanta-*.db"))) == 2
        assert oct(path.stat().st_mode)[-3:] == "600"
        con = sqlite3.connect(path)
        assert con.execute("select name from player").fetchall() == [("Marco",)]
        con.close()
        db.session.remove()
        db.drop_all()


def test_old_database_gets_the_new_user_columns(tmp_path):
    """Un database già online, senza le colonne nate dopo, si aggiorna da solo all'avvio (altrimenti: errore 500)."""
    import sqlite3

    from app import create_app

    class OnDisk(TestConfig):
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'vecchio.db'}"

    con = sqlite3.connect(tmp_path / "vecchio.db")
    con.execute("""CREATE TABLE "user" (id INTEGER PRIMARY KEY, email VARCHAR(255) NOT NULL UNIQUE, name VARCHAR(80) NOT NULL,
                   password_hash VARCHAR(255) NOT NULL, is_admin BOOLEAN NOT NULL DEFAULT 0, is_scorer BOOLEAN NOT NULL DEFAULT 0,
                   balance INTEGER NOT NULL DEFAULT 0, created_at DATETIME NOT NULL)""")  # com'era online prima di questi aggiornamenti
    con.commit()
    con.close()
    app = create_app(OnDisk)  # l'avvio aggiunge le colonne mancanti
    with app.app_context():
        columns = {r[1] for r in sqlite3.connect(tmp_path / "vecchio.db").execute('PRAGMA table_info("user")')}
        assert {"player_id", "token_version", "privacy_accepted_at", "privacy_version"} <= columns
        client = app.test_client()
        token = client.post("/api/auth/register", json={"email": "a@b.it", "name": "Anna", "password": "password123",
                                                         "accept_privacy": True}).json["token"]
        assert client.get("/api/me", headers={"Authorization": f"Bearer {token}"}).json["user"]["player_id"] is None
        db.session.remove()
        db.drop_all()
