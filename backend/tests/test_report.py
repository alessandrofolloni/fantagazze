"""Riepilogo partita, PDF con link firmato ed eliminazione delle partite da admin."""
from conftest import register
from test_scout import _ev, _ids, _lineup, _live_match, _play_set

from app.models import Match, ScoutEvent, db


def _scouted_match(client, admin):
    mid = _live_match(client, admin)
    andrea, simone, davide = _ids("Andrea", "Simone", "Davide")
    for i in range(3):
        _lineup(client, admin, mid)
        _ev(client, admin, mid, kind="point_them", detail="attack_error", player_id=simone)
        _ev(client, admin, mid, kind="point_them", detail="other_error", player_id=davide)
        _ev(client, admin, mid, kind="point_us", detail="ace", player_id=andrea)
        _play_set(client, admin, mid, 24, 18)  # con i tre punti sopra il set finisce 25-20
    return mid


def test_summary_shows_errors_and_how_points_came(client, admin, seeded):
    mid = _scouted_match(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    data = client.get(f"/api/matches/{mid}", headers=mario).json
    s = data["summary"]
    simone = next(p for p in s["players"] if p["name"] == "Simone")
    assert simone["attack_errors"] == 3 and simone["sets_played"] == 3
    davide = next(p for p in s["players"] if p["name"] == "Davide")
    assert davide["other_errors"] == 3
    assert s["points_for"] == 75 and s["points_against"] == 60
    how_them = {h["label"]: h["count"] for h in s["how_them"]}
    assert how_them["Nostri errori in attacco"] == 3 and how_them["Altri nostri errori"] == 3
    assert {h["label"] for h in s["how_us"]} >= {"Ace", "Attacco"}
    assert len(s["per_set"]) == 3 and s["per_set"][0]["score"] == [25, 20]
    assert {c["key"] for c in s["columns"]} >= {"attack_errors", "other_errors", "serve_errors"}
    assert data["report_url"].startswith(f"/api/matches/{mid}/report.pdf?k=")


def test_pdf_link_is_signed_and_works(client, admin, seeded):
    mid = _scouted_match(client, admin)
    url = client.get(f"/api/matches/{mid}", headers=admin).json["report_url"]
    res = client.get(url)  # senza accesso: basta il link
    assert res.status_code == 200 and res.mimetype == "application/pdf" and res.data[:5] == b"%PDF-"
    assert "Scandiano" in res.headers["Content-Disposition"]
    assert client.get(f"/api/matches/{mid}/report.pdf?k=sbagliato").status_code == 404
    assert client.get(f"/api/matches/{mid}/report.pdf").status_code == 404


def test_partial_report_during_the_match(client, admin, seeded):
    mid = _live_match(client, admin)
    assert client.get(f"/api/matches/{mid}", headers=admin).json["report_url"] is None  # niente dati ancora
    _lineup(client, admin, mid)
    _play_set(client, admin, mid, 25, 20)
    data = client.get(f"/api/matches/{mid}", headers=admin).json
    assert data["summary"]["per_set"][0]["score"] == [25, 20]
    assert client.get(f"/api/scout/matches/{mid}", headers=admin).json["report_url"] == data["report_url"]
    res = client.get(data["report_url"])
    assert res.status_code == 200 and res.data.startswith(b"%PDF")


def test_manual_referto_with_every_number(client, admin, seeded):
    from app import report
    mid = _live_match(client, admin)
    andrea = _ids("Andrea")[0]
    row = {"player_id": andrea, "played": True, "points": 18, "aces": 0, "blocks": 0, "serve_errors": 1,
           "attack_errors": 3, "blocked": 3, "other_errors": 1, "attacks_in_play": 13, "serves_in_play": 9}
    res = client.put(f"/api/admin/matches/{mid}/result", headers=admin,
                     json={"sets_won": 3, "sets_lost": 0, "stats": [row]})
    assert res.status_code == 200, res.json
    s = next(x for x in res.json["match"]["stats"] if x["player_id"] == andrea)
    assert (s["blocked"], s["attacks_in_play"], s["serves_in_play"], s["other_errors"]) == (3, 13, 9, 1)
    a = report.summary(db.session.get(Match, mid))["players"][0]
    assert a["attacks"] == 37 and a["attack_eff"] == 32.4
    bad = {**row, "blocked": -1}
    assert client.put(f"/api/admin/matches/{mid}/result", headers=admin,
                      json={"sets_won": 3, "sets_lost": 0, "stats": [bad]}).status_code == 400


def test_admin_deletes_live_match_with_refunds(client, admin, seeded):
    from test_flow import _setup_match
    match = _setup_match(client, admin)
    mid = match["id"]
    client.post(f"/api/admin/matches/{mid}/publish", headers=admin)
    mario = register(client, "mario@test.it", "Mario")
    assert client.post("/api/bets", headers=mario, json={"option_id": match["options"][0]["id"], "stake": 300}).status_code == 201
    from datetime import timedelta
    from app.models import utcnow
    db.session.get(Match, mid).starts_at = utcnow() - timedelta(minutes=5)
    db.session.commit()
    _lineup(client, admin, mid)  # partita in corso con scout
    assert client.delete(f"/api/admin/matches/{mid}", headers=mario).status_code == 403
    res = client.delete(f"/api/admin/matches/{mid}", headers=admin)
    assert res.status_code == 200 and res.json["refunded"] == 1
    assert db.session.get(Match, mid) is None and ScoutEvent.query.count() == 0
    assert client.get("/api/me", headers=mario).json["user"]["balance"] == 1000


def test_settled_match_cannot_be_deleted(client, admin, seeded):
    mid = _scouted_match(client, admin)
    detail = client.get(f"/api/admin/matches/{mid}", headers=admin).json
    overrides = {k: "lost" for k, v in detail["preview"].items() if v == "pending"}
    client.post(f"/api/admin/matches/{mid}/settle", headers=admin, json={"overrides": overrides})
    res = client.delete(f"/api/admin/matches/{mid}", headers=admin)
    assert res.status_code == 400 and "chiusa" in res.json["error"]


def test_player_page_per_match_and_summary(client, admin, seeded):
    mid = _scouted_match(client, admin)  # 3 set, Andrea: 3 ace + 72 attacco, Simone: 3 errori in attacco
    mario = register(client, "mario@test.it", "Mario")
    simone = _ids("Simone")[0]
    andrea = _ids("Andrea")[0]
    data = client.get(f"/api/players/{andrea}", headers=mario).json
    assert data["player"]["name"] == "Andrea" and set(data["player"]) == {"id", "name", "number", "role"}
    m = data["matches"][0]
    assert m["match_id"] == mid and m["points"] == 75 and m["aces"] == 3 and m["result"] == "3-0" and not m["live"]
    s = data["summary"]
    assert s["matches"] == 1 and s["sets"] == 3 and s["per_set"]["points"] == 25.0
    assert s["team_share"] == 100 and s["points_mix"]["aces"] == 4 and s["starter_share"] == 100
    sim = client.get(f"/api/players/{simone}", headers=mario).json["summary"]
    assert sim["errors"] == 3 and sim["errors_per_set"] == 1.0 and sim["points_per_error"] == 0
    # chi non ha mai giocato: nessun riepilogo, nessun errore
    luca = _ids("Luca")[0]
    assert client.get(f"/api/players/{luca}", headers=mario).json["summary"] is None


def test_efficiency_blocked_and_in_play_actions(client, admin, seeded):
    from app import report
    mid = _live_match(client, admin)
    andrea, simone = _ids("Andrea", "Simone")  # opposto e schiacciatore
    _lineup(client, admin, mid)
    ok = lambda r: r.status_code == 200 or print(r.json)
    # l'esempio: opposto con 18 punti su 37 attacchi, 3 errori e 3 murate prese
    for _ in range(18):
        assert ok(_ev(client, admin, mid, kind="point_us", detail="attack", player_id=andrea))
    for detail in ("attack_error", "blocked"):
        for _ in range(3):
            assert ok(_ev(client, admin, mid, kind="point_them", detail=detail, player_id=andrea))
    for _ in range(13):
        assert ok(_ev(client, admin, mid, kind="rally", detail="attack", player_id=andrea))
    # battuta: 1 ace, 2 errori, 5 in gioco
    assert ok(_ev(client, admin, mid, kind="point_us", detail="ace", player_id=simone))
    for _ in range(2):
        assert ok(_ev(client, admin, mid, kind="point_them", detail="serve_error", player_id=simone))
    for _ in range(5):
        assert ok(_ev(client, admin, mid, kind="rally", detail="serve", player_id=simone))
    # azioni senza punto: il punteggio non cambia, la murata presa va agli avversari
    state = client.get(f"/api/scout/matches/{mid}", headers=admin).json
    assert state["sets"][-1] == [19, 8]
    assert state["log"][0]["text"].startswith("Battuta in campo")
    # validazioni
    assert _ev(client, admin, mid, kind="rally", detail="muro", player_id=andrea).status_code == 400
    assert _ev(client, admin, mid, kind="point_them", detail="blocked").status_code == 400  # serve chi

    s = report.summary(db.session.get(Match, mid))
    a = next(p for p in s["players"] if p["name"] == "Andrea")
    assert (a["attack"], a["attack_errors"], a["blocked"], a["attacks"]) == (18, 3, 3, 37)
    assert a["kill_pct"] == 48.6 and a["attack_eff"] == 32.4
    assert a["flags"]["kill_pct"] is True and a["flags"]["attack_eff"] is False  # opposto sotto il 50%
    si = next(p for p in s["players"] if p["name"] == "Simone")
    assert si["serves"] == 8 and "serve_eff" not in si  # niente efficienza in battuta
    assert si["attacks"] == 0 and si["kill_pct"] is None
    assert s["efficiency"]["attack"] and "serve" not in s["efficiency"]
    assert s["totals"]["attack_eff"] == 32.4 and s["totals"]["blocked"] == 3
    how_them = {h["label"]: h["count"] for h in s["how_them"]}
    assert how_them["Murate prese"] == 3
    # undo di un'azione in gioco
    client.delete(f"/api/scout/matches/{mid}/events/last", headers=admin)
    assert report.summary(db.session.get(Match, mid))["players"][1]["serves"] == 7
    from app.report import pdf
    assert pdf(db.session.get(Match, mid), "Gazze", "Prima").startswith(b"%PDF")


def test_efficiency_without_in_play_actions(client, admin, seeded):
    """Senza attacchi "in campo" i totali sono la somma di quello che c'è e una nota avvisa."""
    from app import report
    mid = _scouted_match(client, admin)
    s = report.summary(db.session.get(Match, mid))
    assert s["efficiency"]["attack"] is False
    simone = next(p for p in s["players"] if p["name"] == "Simone")
    assert simone["attacks"] == simone["attack"] + simone["attack_errors"] + simone["blocked"]
    assert s["totals"]["points"] == sum(p["points"] for p in s["players"])
    assert [g["label"] for g in s["groups"]] == ["", "Attacco", "Battuta", "Muro", "Altro"]


def test_test_match_for_scout(client, admin, seeded):
    res = client.post("/api/admin/matches/test", headers=admin)
    assert res.status_code == 201
    mid = res.json["match"]["id"]
    assert res.json["match"]["is_test"] is True
    _lineup(client, admin, mid)
    assert _ev(client, admin, mid, kind="point_us", detail="attack", player_id=_ids("Andrea")[0]).status_code == 200
    mario = register(client, "mario@test.it", "Mario")
    assert mid not in [m["id"] for m in client.get("/api/matches", headers=mario).json["matches"]]
    assert client.get(f"/api/matches/{mid}", headers=mario).status_code == 404
    assert mid in [m["id"] for m in client.get("/api/matches", headers=admin).json["matches"]]
    assert mid in [m["id"] for m in client.get("/api/scout/matches", headers=admin).json["matches"]]
    assert client.post(f"/api/admin/matches/{mid}/settle", headers=admin, json={}).status_code == 400
    # non entra nella scheda giocatore
    assert client.get(f"/api/players/{_ids('Andrea')[0]}", headers=mario).json["matches"] == []
    assert client.delete(f"/api/admin/matches/{mid}", headers=admin).status_code == 200
    assert db.session.get(Match, mid) is None


def test_manual_referto_points_are_the_sum(client, admin, seeded):
    """Nel referto a mano si scrivono attacchi punto, ace e muri: i punti si calcolano."""
    mid = _live_match(client, admin)
    andrea = _ids("Andrea")[0]
    row = {"player_id": andrea, "played": True, "attack": 12, "aces": 2, "blocks": 3, "serve_errors": 0}
    res = client.put(f"/api/admin/matches/{mid}/result", headers=admin, json={"sets_won": 3, "sets_lost": 0, "stats": [row]})
    assert res.status_code == 200, res.json
    s = next(x for x in res.json["match"]["stats"] if x["player_id"] == andrea)
    assert s["points"] == 17 and s["attack"] == 12
