from conftest import register


def test_register_gives_starting_points(client):
    headers = register(client, "mario@test.it", "Mario")
    me = client.get("/api/me", headers=headers).json["user"]
    assert me["balance"] == 1000
    assert me["is_admin"] is False
    tx = client.get("/api/transactions", headers=headers).json["transactions"]
    assert [t["kind"] for t in tx] == ["start"]


def test_admin_email_becomes_admin(client, admin):
    assert client.get("/api/me", headers=admin).json["user"]["is_admin"] is True


def test_duplicate_and_invalid_registration(client):
    register(client, "mario@test.it")
    assert client.post("/api/auth/register", json={"email": "MARIO@test.it", "name": "Mario",
                                                   "password": "password123", "accept_privacy": True}).status_code == 409
    assert client.post("/api/auth/register", json={"email": "x", "name": "Mario",
                                                   "password": "password123", "accept_privacy": True}).status_code == 400
    assert client.post("/api/auth/register", json={"email": "a@b.it", "name": "Mario",
                                                   "password": "corta", "accept_privacy": True}).status_code == 400


def test_invite_code(app, client):
    app.config["INVITE_CODE"] = "SQUADRA"
    body = {"email": "a@b.it", "name": "Mario", "password": "password123", "accept_privacy": True}
    assert client.post("/api/auth/register", json=body).status_code == 400
    assert client.post("/api/auth/register", json={**body, "invite_code": "SQUADRA"}).status_code == 201


def test_login_and_protection(client):
    register(client, "mario@test.it", password="password123")
    assert client.post("/api/auth/login", json={"email": "mario@test.it", "password": "sbagliata"}).status_code == 401
    res = client.post("/api/auth/login", json={"email": "Mario@test.it", "password": "password123", "accept_privacy": True})
    assert res.status_code == 200
    headers = {"Authorization": f"Bearer {res.json['token']}"}
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers={"Authorization": "Bearer garbage"}).status_code == 401
    assert client.get("/api/admin/players", headers=headers).status_code == 403


def test_change_password(client):
    headers = register(client, "mario@test.it", password="password123")
    assert client.post("/api/auth/password", headers=headers,
                       json={"current": "no", "new": "nuovapass1"}).status_code == 400
    assert client.post("/api/auth/password", headers=headers,
                       json={"current": "password123", "new": "nuovapass1"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": "mario@test.it", "password": "nuovapass1"}).status_code == 200


def test_admin_reset_password(client, admin):
    register(client, "mario@test.it")
    users = client.get("/api/admin/users", headers=admin).json["users"]
    mario = next(u for u in users if u["email"] == "mario@test.it")
    temp = client.post(f"/api/admin/users/{mario['id']}/reset-password", headers=admin).json["temporary_password"]
    assert client.post("/api/auth/login", json={"email": "mario@test.it", "password": temp}).status_code == 200


def test_roster_paste_and_setup_status(client, admin):
    text = "1 Mario Rossi palleggiatore titolare\n\n#7, Luca Bianchi, opposto *\nGiorgio Verdi\n12 Piero L\nBeppe Allenatore"
    res = client.post("/api/admin/players/bulk", headers=admin, json={"text": text})
    assert res.status_code == 201, res.json
    got = [(p["number"], p["name"], p["role"], p["starter"]) for p in res.json["players"]]
    assert got == [(1, "Mario Rossi", "P", True), (7, "Luca Bianchi", "O", True), (None, "Giorgio Verdi", "S", False),
                   (12, "Piero", "L", False), (None, "Beppe", "A", False)]
    pid = res.json["players"][2]["id"]
    res = client.put(f"/api/admin/players/{pid}", headers=admin, json={"starter": True})
    assert res.json["player"]["starter"] is True

    # una riga sbagliata non salva niente
    res = client.post("/api/admin/players/bulk", headers=admin, json={"text": "5 Ugo\n150 Troppo Alto"})
    assert res.status_code == 400 and "Riga 2" in res.json["error"]

    setup = client.get("/api/admin/setup", headers=admin).json
    assert setup["players"] == 5 and setup["opponents"] == 0 and setup["users"] == 1
    rules = client.get("/api/rules", headers=admin).json
    assert rules["team_name"] == "Gazze Bulls" and "Prima Divisione" in rules["league_name"]


def test_prova_login_only_in_prova_mode(client, app):
    assert client.post("/api/auth/prova").status_code == 404
    assert client.get("/api/rules").json["prova"] is False
    app.config["PROVA"] = True
    res = client.post("/api/auth/prova")
    assert res.status_code == 200 and res.json["user"]["is_admin"] and res.json["user"]["can_scout"]
    again = client.post("/api/auth/prova").json["user"]
    assert again["id"] == res.json["user"]["id"]  # sempre lo stesso utente


def test_teammates_see_only_name_and_number(client, admin, seeded):
    from conftest import register
    mario = register(client, "mario@test.it", "Mario")
    players = client.get("/api/players", headers=mario).json["players"]
    assert players and set(players[0]) == {"id", "name", "number", "role", "season", "absent"}  # niente titolari presunti
    assert client.get("/api/admin/players", headers=mario).status_code == 403


def test_invite_code_ignores_case_and_spaces(client, app):
    app.config["INVITE_CODE"] = "GAZZEBULLS27"
    body = {"email": "a@test.it", "name": "Anna", "password": "password123", "accept_privacy": True}
    assert client.post("/api/auth/register", json=body).status_code == 400
    assert client.post("/api/auth/register", json={**body, "invite_code": "SBAGLIATO"}).status_code == 400
    assert client.post("/api/auth/register", json={**body, "invite_code": " gazze bulls27 "}).status_code == 201


def test_admin_deletes_accounts(client, admin):
    from conftest import register
    register(client, "sbaglio@test.it", "Sbaglio")
    users = {u["email"]: u for u in client.get("/api/admin/users", headers=admin).json["users"]}
    me, wrong = users["admin@test.it"], users["sbaglio@test.it"]
    assert client.delete(f"/api/admin/users/{me['id']}", headers=admin).status_code == 400
    assert client.delete(f"/api/admin/users/{wrong['id']}", headers=admin).status_code == 200
    emails = [u["email"] for u in client.get("/api/admin/users", headers=admin).json["users"]]
    assert emails == ["admin@test.it"]


def test_admin_deletes_account_with_bets_and_all_data(client, admin, seeded):
    from conftest import register
    from test_stats import _day
    from app.models import Bet, Pack, Transaction, User, db
    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")
    _day(client, admin, [(mario, 100), (luigi, 50)])
    client.get("/api/stickers", headers=mario)
    uid = next(u["id"] for u in client.get("/api/admin/users", headers=admin).json["users"] if u["email"] == "mario@test.it")
    assert client.delete(f"/api/admin/users/{uid}", headers=admin).status_code == 200
    assert db.session.get(User, uid) is None
    assert not Bet.query.filter_by(user_id=uid).count() and not Pack.query.filter_by(user_id=uid).count()
    assert not Transaction.query.filter_by(user_id=uid).count()
    names = [r["name"] for r in client.get("/api/leaderboard", headers=luigi).json["leaderboard"]]
    assert "Mario" not in names and "Luigi" in names


def test_api_shows_only_what_is_needed(client, admin, seeded):
    """Prima dell'accesso poche cose, risposte mai in cache, compagni con codici che non si indovinano."""
    anon = client.get("/api/rules")
    assert set(anon.json) <= {"prova", "invite_required", "team_name", "team_slug", "sport", "league_name"}
    assert anon.headers["Cache-Control"] == "no-store"
    mario = register(client, "mario@test.it", "Mario")
    board = client.get("/api/leaderboard", headers=mario).json["leaderboard"]
    assert all(isinstance(r["id"], str) and not r["id"].isdigit() for r in board)
    assert "email" not in str(board)
    other = next(r["id"] for r in board if r["name"] == "Mario")
    assert client.get(f"/api/users/{other}/profile", headers=mario).status_code == 200
    assert client.get("/api/users/2/profile", headers=mario).status_code == 404  # il numero vero non apre niente
