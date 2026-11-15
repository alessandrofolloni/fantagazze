from datetime import timedelta

from conftest import future, register

from app.models import BetOption, Match, Player, db, utcnow


SETS_3_1 = [[25, 20], [22, 25], [25, 18], [26, 24]]


def _setup_match(client, admin, strength=3):
    opp = client.post("/api/admin/opponents", headers=admin, json={"name": "Scandiano", "strength": strength}).json
    res = client.post("/api/admin/matches", headers=admin,
                      json={"opponent_id": opp["opponent"]["id"], "starts_at": future(), "home": True})
    assert res.status_code == 201, res.json
    return res.json["match"]


def _option(match, template):
    return next(o for o in match["options"] if o["template"] == template)


def _add_custom(client, admin, match_id, label, odds):
    res = client.post(f"/api/admin/matches/{match_id}/options", headers=admin, json={"label": label, "odds": odds})
    assert res.status_code == 201, res.json
    return next(o for o in res.json["match"]["options"] if o["label"] == label)


def test_full_matchday(client, admin, seeded):
    match = _setup_match(client, admin)
    mid = match["id"]
    assert match["status"] == "draft" and len(match["options"]) == 30

    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")

    # in bozza i giocatori non la vedono
    assert client.get(f"/api/matches/{mid}", headers=mario).status_code == 404
    cal = client.get("/api/matches", headers=mario).json["matches"]  # in calendario sì, ma senza quote
    assert [m["status"] for m in cal] == ["draft"] and cal[0]["options"] == 0

    custom = _add_custom(client, admin, mid, "Il coach si arrabbia", 2.5)
    assert client.post(f"/api/admin/matches/{mid}/publish", headers=admin).status_code == 200
    detail = client.get(f"/api/matches/{mid}", headers=mario).json
    assert detail["accepting_bets"] is True and len(detail["options"]) == 31
    assert "bettors" not in detail["options"][0]  # chi ha puntato cosa resta segreto fino all'inizio

    options = client.get(f"/api/admin/matches/{mid}", headers=admin).json["match"]["options"]
    first, second = options[0], options[1]

    # puntate
    r = client.post("/api/bets", headers=mario, json={"option_id": first["id"], "stake": 200})
    assert r.status_code == 201 and r.json["balance"] == 800
    assert client.post("/api/bets", headers=mario, json={"option_id": first["id"], "stake": 50}).status_code == 409
    assert client.post("/api/bets", headers=mario, json={"option_id": second["id"], "stake": 5}).status_code == 400
    assert client.post("/api/bets", headers=mario, json={"option_id": second["id"], "stake": 900}).status_code == 400
    assert client.post("/api/bets", headers=mario, json={"option_id": second["id"], "stake": 100}).status_code == 201
    assert client.post("/api/bets", headers=luigi, json={"option_id": custom["id"], "stake": 300}).status_code == 201
    assert client.post("/api/bets", headers=luigi, json={"option_id": first["id"], "stake": 100}).status_code == 201

    # la classifica conta anche i punti in gioco
    board = client.get("/api/leaderboard", headers=mario).json["leaderboard"]
    assert {r["name"]: r["total"] for r in board}["Mario"] == 1000

    # chiusura e referto
    assert client.post(f"/api/admin/matches/{mid}/lock", headers=admin).status_code == 200
    assert client.post("/api/bets", headers=mario, json={"option_id": options[2]["id"], "stake": 10}).status_code == 400
    assert "bettors" in client.get(f"/api/matches/{mid}", headers=mario).json["options"][0]

    players = Player.query.all()
    stats = [{"player_id": p.id, "played": True, "points": 3, "aces": 1, "blocks": 1, "serve_errors": 1}
             for p in players]
    bad = client.put(f"/api/admin/matches/{mid}/result", headers=admin,
                     json={"sets_won": 2, "sets_lost": 2, "stats": stats})
    assert bad.status_code == 400
    res = client.put(f"/api/admin/matches/{mid}/result", headers=admin,
                     json={"sets_won": 3, "sets_lost": 1, "stats": stats, "set_scores": SETS_3_1, "subs": 5, "timeouts": 3})
    assert res.status_code == 200
    preview = res.json["preview"]
    assert preview[str(custom["id"])] == "pending"

    # le scommesse a mano vanno decise dall'admin
    assert client.post(f"/api/admin/matches/{mid}/settle", headers=admin, json={}).status_code == 400
    overrides = {str(custom["id"]): "won", str(first["id"]): "won", str(second["id"]): "lost"}
    assert client.post(f"/api/admin/matches/{mid}/settle", headers=admin,
                       json={"overrides": overrides}).status_code == 200

    me_mario = client.get("/api/me", headers=mario).json["user"]
    me_luigi = client.get("/api/me", headers=luigi).json["user"]
    win_first = round(200 * first["odds"])
    assert me_mario["balance"] == 1000 - 200 - 100 + win_first + 100
    assert me_luigi["balance"] == 1000 - 300 - 100 + round(300 * 2.5) + round(100 * first["odds"]) + 100

    bets = client.get("/api/bets/mine", headers=mario).json["bets"]
    assert sorted(b["status"] for b in bets) == ["lost", "won"]
    assert client.post(f"/api/admin/matches/{mid}/settle", headers=admin, json={}).status_code == 400

    settled = client.get(f"/api/matches/{mid}", headers=mario).json
    assert settled["match"]["status"] == "settled" and settled["stats"]

    roster = client.get("/api/players", headers=mario).json["players"]
    assert all(p["season"]["matches"] == 1 for p in roster)


def test_automatic_outcomes(app, client, admin, seeded):
    match = _setup_match(client, admin)
    mid = match["id"]
    m = db.session.get(Match, mid)
    star = Player.query.filter_by(name="Andrea").one()
    bench = Player.query.filter_by(name="Riccardo").one()
    for o in list(m.options):
        db.session.delete(o)
    m.options = [
        BetOption(template="points_min", player_id=star.id, threshold=15, label="a", odds=2),
        BetOption(template="aces_min", player_id=star.id, threshold=3, label="b", odds=2),
        BetOption(template="serve_errors_max", player_id=bench.id, threshold=1, label="c", odds=2),
        BetOption(template="plays", player_id=bench.id, label="d", odds=2),
        BetOption(template="top_scorer", player_id=star.id, label="e", odds=2),
        BetOption(template="win_3_1", label="f", odds=2),
        BetOption(template="tie_break", label="g", odds=2),
        BetOption(template="team_aces_min", threshold=3, label="h", odds=2),
        BetOption(template="yellow_card", player_id=star.id, label="i", odds=2),
    ]
    db.session.commit()
    client.post(f"/api/admin/matches/{mid}/publish", headers=admin)
    stats = [
        {"player_id": star.id, "played": True, "points": 18, "aces": 2, "blocks": 3, "serve_errors": 2,
         "yellow_card": True},
        {"player_id": bench.id, "played": False, "points": 5},  # non entra: le statistiche vengono azzerate
    ]
    res = client.put(f"/api/admin/matches/{mid}/result", headers=admin,
                     json={"sets_won": 3, "sets_lost": 1, "stats": stats, "set_scores": SETS_3_1, "subs": 5, "timeouts": 3})
    by_label = {o["label"]: res.json["preview"][str(o["id"])] for o in res.json["match"]["options"]}
    assert by_label == {"a": "won", "b": "lost", "c": "void", "d": "lost", "e": "won", "f": "won",
                        "g": "lost", "h": "lost", "i": "won"}


def test_void_bet_refunds_stake(client, admin, seeded):
    match = _setup_match(client, admin)
    mid = match["id"]
    custom = _add_custom(client, admin, mid, "Si gioca", 1.5)
    client.post(f"/api/admin/matches/{mid}/publish", headers=admin)
    mario = register(client, "mario@test.it")
    client.post("/api/bets", headers=mario, json={"option_id": custom["id"], "stake": 100})
    client.put(f"/api/admin/matches/{mid}/result", headers=admin, json={"sets_won": 0, "sets_lost": 3, "stats": [],
                                                                    "set_scores": [[20, 25], [18, 25], [23, 25]], "subs": 4, "timeouts": 2})
    res = client.post(f"/api/admin/matches/{mid}/settle", headers=admin,
                      json={"overrides": {str(custom["id"]): "void"}})
    assert res.status_code == 200, res.json
    assert client.get("/api/me", headers=mario).json["user"]["balance"] == 1000 + 100


def test_cancel_match_refunds_everyone(client, admin, seeded):
    match = _setup_match(client, admin)
    mid = match["id"]
    client.post(f"/api/admin/matches/{mid}/publish", headers=admin)
    mario = register(client, "mario@test.it")
    client.post("/api/bets", headers=mario, json={"option_id": match["options"][0]["id"], "stake": 400})
    assert client.get("/api/me", headers=mario).json["user"]["balance"] == 600
    assert client.post(f"/api/admin/matches/{mid}/cancel", headers=admin).status_code == 200
    assert client.get("/api/me", headers=mario).json["user"]["balance"] == 1000
    assert client.post(f"/api/admin/matches/{mid}/cancel", headers=admin).status_code == 400


def test_bets_close_at_kickoff(client, admin, seeded):
    match = _setup_match(client, admin)
    mid = match["id"]
    client.post(f"/api/admin/matches/{mid}/publish", headers=admin)
    db.session.get(Match, mid).starts_at = utcnow() - timedelta(minutes=1)
    db.session.commit()
    mario = register(client, "mario@test.it")
    r = client.post("/api/bets", headers=mario, json={"option_id": match["options"][0]["id"], "stake": 10})
    assert r.status_code == 400
    assert client.get(f"/api/matches/{mid}", headers=mario).json["match"]["status"] == "locked"


def test_draft_editing_rules(client, admin, seeded):
    match = _setup_match(client, admin)
    mid = match["id"]
    oid = match["options"][0]["id"]
    assert client.put(f"/api/admin/options/{oid}", headers=admin, json={"odds": 3.33}).json["option"]["odds"] == 3.33
    assert client.put(f"/api/admin/options/{oid}", headers=admin, json={"odds": 0.5}).status_code == 400
    assert client.delete(f"/api/admin/options/{oid}", headers=admin).status_code == 200
    assert client.post(f"/api/admin/matches/{mid}/generate", headers=admin, json={"count": 8}).json["match"][
        "options"].__len__() == 8
    client.post(f"/api/admin/matches/{mid}/publish", headers=admin)
    # pubblicata ma non iniziata: si possono ancora cambiare le scommesse
    assert client.post(f"/api/admin/matches/{mid}/generate", headers=admin).status_code == 200


def test_admin_adjust_points(client, admin):
    register(client, "mario@test.it", "Mario")
    uid = next(u["id"] for u in client.get("/api/admin/users", headers=admin).json["users"] if u["name"] == "Mario")
    assert client.post(f"/api/admin/users/{uid}/adjust", headers=admin, json={"amount": -2000}).status_code == 400
    assert client.post(f"/api/admin/users/{uid}/adjust", headers=admin,
                       json={"amount": 250, "note": "Premio MVP"}).json["user"]["balance"] == 1250


def test_player_validation(client, admin):
    assert client.post("/api/admin/players", headers=admin, json={"name": "X", "role": "Z"}).status_code == 400
    assert client.post("/api/admin/players", headers=admin, json={"name": "X", "skill": 7}).status_code == 400
    res = client.post("/api/admin/players", headers=admin,
                      json={"name": "Nuovo", "number": 14, "role": "C", "skill": 4, "usage": "titolare"})
    assert res.status_code == 201
    pid = res.json["player"]["id"]
    assert client.put(f"/api/admin/players/{pid}", headers=admin, json={"active": False}).json["player"]["active"] is False


def test_postponed_match_reopens_bets(client, admin, seeded):
    """Partita rinviata: l'admin sposta l'orario e si torna a scommettere fino al nuovo inizio."""
    match = _setup_match(client, admin)
    mid = match["id"]
    client.post(f"/api/admin/matches/{mid}/publish", headers=admin)
    past = (utcnow() - timedelta(minutes=10)).isoformat() + "Z"
    client.put(f"/api/admin/matches/{mid}", headers=admin, json={"starts_at": past})
    mario = register(client, "mario@test.it")
    opt = match["options"][0]["id"]
    assert client.post("/api/bets", headers=mario, json={"option_id": opt, "stake": 50}).status_code == 400
    res = client.put(f"/api/admin/matches/{mid}", headers=admin, json={"starts_at": future(48)})
    assert res.status_code == 200
    assert client.post("/api/bets", headers=mario, json={"option_id": opt, "stake": 50}).status_code == 201


def test_regenerate_after_publish_refunds_bets(client, admin, seeded):
    match = _setup_match(client, admin)
    mid = match["id"]
    client.post(f"/api/admin/matches/{mid}/publish", headers=admin)
    mario = register(client, "mario@test.it")
    old = match["options"][0]
    assert client.post("/api/bets", headers=mario, json={"option_id": old["id"], "stake": 200}).status_code == 201

    res = client.post(f"/api/admin/matches/{mid}/generate", headers=admin, json={"count": 10})
    assert res.status_code == 200 and res.json["refunded"] == 1
    assert len(res.json["match"]["options"]) == 10
    assert all(o["bets_count"] == 0 for o in res.json["match"]["options"])
    me = client.get("/api/me", headers=mario).json["user"]
    assert me["balance"] == 1000
    assert client.get("/api/bets/mine", headers=mario).json["bets"] == []
    assert client.get("/api/transactions", headers=mario).json["transactions"][0]["kind"] == "refund"

    # a partita iniziata non si cambia più niente
    db.session.get(Match, mid).starts_at = utcnow() - timedelta(minutes=1)
    db.session.commit()
    assert client.post(f"/api/admin/matches/{mid}/generate", headers=admin, json={}).status_code == 400
    # e un giocatore non può farlo
    assert client.post(f"/api/admin/matches/{mid}/generate", headers=mario, json={}).status_code == 403


def test_calendar_match_without_odds_then_generate(client, admin, seeded):
    """Una partita nuova entra nel calendario di tutti con palestra e indirizzo, senza quote; le quote si generano dopo."""
    from conftest import future, register
    from app.models import Opponent
    mario = register(client, "mario@test.it", "Mario")
    opp = Opponent.query.first() or Opponent(name="Avversari", strength=3)
    from app.models import db as _db
    _db.session.add(opp)
    _db.session.commit()
    res = client.post("/api/admin/matches", headers=admin, json={
        "opponent_id": opp.id, "starts_at": future(72), "home": False, "generate": False,
        "venue": "Palazzetto Rosso", "address": "Via Roma 1, Cavriago"})
    assert res.status_code == 201 and res.json["source"] is None
    mid = res.json["match"]["id"]
    assert res.json["match"]["options"] == [] and res.json["match"]["venue"] == "Palazzetto Rosso"
    # tutti la vedono nel calendario, con la palestra e senza scommesse; il dettaglio con le quote non c'è ancora
    cal = client.get("/api/matches", headers=mario).json["matches"]
    row = next(m for m in cal if m["id"] == mid)
    assert row["venue"] == "Palazzetto Rosso" and row["address"] == "Via Roma 1, Cavriago" and row["options"] == 0 and row["admin_status"] == "draft"
    assert client.get(f"/api/matches/{mid}", headers=mario).status_code == 404
    # le quote si generano quando serve, poi si pubblica
    assert client.post(f"/api/admin/matches/{mid}/generate", headers=admin, json={}).status_code == 200
    assert client.post(f"/api/admin/matches/{mid}/publish", headers=admin).status_code == 200
    assert client.get(f"/api/matches/{mid}", headers=mario).status_code == 200
    assert next(m for m in client.get("/api/matches", headers=mario).json["matches"] if m["id"] == mid)["options"] > 0
    # palestra corretta dopo: si può anche a partita chiusa; il suggerimento riprende l'ultima trasferta con lo stesso avversario
    assert client.put(f"/api/admin/matches/{mid}", headers=admin, json={"venue": "Palazzetto Blu"}).json["match"]["venue"] == "Palazzetto Blu"
    hint = client.get(f"/api/admin/venue-hints?home=0&opponent_id={opp.id}", headers=admin).json
    assert hint["venue"] == "Palazzetto Blu" and hint["address"] == "Via Roma 1, Cavriago"
    # senza «generate» si comporta come prima: quote subito
    old = client.post("/api/admin/matches", headers=admin, json={"opponent_id": opp.id, "starts_at": future(96), "home": True}).json["match"]
    assert len(old["options"]) > 0
