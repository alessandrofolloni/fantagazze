"""Funzioni accese dall'admin, conferma del codice, segnalazioni, posizioni e rotazioni nello scout, campetto."""
import smtplib

import pytest
from conftest import future, register
from test_scout import SIX, _ev, _ids, _live_match

from app import report
from app.models import Feedback, Match, db


def _features(client, admin, **flags):
    res = client.put("/api/admin/features", headers=admin, json=flags)
    assert res.status_code == 200, res.json
    return res.json["features"]


# ---------- funzioni accese o spente ----------

def test_features_default_and_toggle(client, admin):
    mario = register(client, "mario@test.it", "Mario")
    assert client.get("/api/rules").json["features"] == {"bets": True, "scout": True, "court": False, "stickers": True}
    assert client.put("/api/admin/features", headers=mario, json={"bets": False}).status_code == 403
    assert _features(client, admin, court=True) == {"bets": True, "scout": True, "court": True, "stickers": True}
    # il campetto vive dentro lo scout: spento lo scout, è spento anche lui
    assert _features(client, admin, scout=False) == {"bets": True, "scout": False, "court": False, "stickers": True}
    assert client.get("/api/scout/matches", headers=admin).status_code == 403


def test_without_bets_matches_still_work(client, admin, seeded):
    _features(client, admin, bets=False)
    opp = client.post("/api/admin/opponents", headers=admin, json={"name": "Scandiano", "strength": 3}).json
    res = client.post("/api/admin/matches", headers=admin,
                      json={"opponent_id": opp["opponent"]["id"], "starts_at": future()})
    assert res.status_code == 201 and res.json["source"] == "spente" and res.json["match"]["options"] == []
    mid = res.json["match"]["id"]
    assert client.post(f"/api/admin/matches/{mid}/publish", headers=admin).status_code == 200
    assert client.post(f"/api/admin/matches/{mid}/generate", headers=admin, json={}).status_code == 403
    mario = register(client, "mario@test.it", "Mario")
    assert client.get(f"/api/matches/{mid}", headers=mario).status_code == 200
    res = client.put(f"/api/matches/{mid}/prediction", headers=mario, json={"sets_won": 3, "sets_lost": 0})
    assert res.status_code == 403 and res.json["feature_off"] == "bets"
    assert client.post("/api/bets", headers=mario, json={"option_id": 1, "stake": 10}).status_code == 403


# ---------- registrazione: conferma del codice ----------

def test_check_invite(client, app):
    app.config["INVITE_CODE"] = "GAZZE27"
    assert client.post("/api/auth/check-invite", json={"invite_code": "sbagliato"}).status_code == 400
    res = client.post("/api/auth/check-invite", json={"invite_code": " gazze 27"})
    assert res.status_code == 200 and res.json["team_name"] == "Gazze Bulls"


# ---------- segnalazioni ----------

@pytest.fixture
def mailbox(app, monkeypatch):
    app.config.update(REPORT_EMAIL="capo@test.it", MAIL_SERVER="smtp.test", MAIL_USERNAME="app@test.it",
                      MAIL_PASSWORD="segreta", FEEDBACK_PER_DAY=2)
    sent = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            assert host == "smtp.test"

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self):
            pass

        def login(self, user, password):
            assert (user, password) == ("app@test.it", "segreta")

        def send_message(self, msg):
            sent.append(msg)

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    return sent


def test_feedback_off_without_mail_settings(client):
    mario = register(client, "mario@test.it", "Mario")
    assert client.get("/api/rules").json["feedback"] is False
    res = client.post("/api/feedback", headers=mario, json={"kind": "bug", "text": "Non vedo la classifica"})
    assert res.status_code == 503 and Feedback.query.count() == 0


def test_feedback_is_emailed(client, mailbox):
    mario = register(client, "mario@test.it", "Mario")
    assert client.get("/api/rules").json["feedback"] is True
    assert client.post("/api/feedback", headers=mario, json={"text": "corto"}).status_code == 400
    res = client.post("/api/feedback", headers=mario,
                      json={"kind": "idea", "text": "Mettete la classifica dei muri", "page": "/squadra"})
    assert res.status_code == 201
    msg = mailbox[0]
    assert msg["To"] == "capo@test.it" and msg["Reply-To"] == "mario@test.it" and "Idea" in msg["Subject"]
    assert "Mettete la classifica dei muri" in msg.get_content() and "/squadra" in msg.get_content()
    assert Feedback.query.one().emailed is True
    assert client.post("/api/feedback", headers=mario, json={"text": "Seconda segnalazione"}).status_code == 201
    assert client.post("/api/feedback", headers=mario, json={"text": "Terza segnalazione"}).status_code == 400


# ---------- scout: posizioni e rotazioni ----------

def _positions_lineup(client, admin, mid, serve="us"):
    # in ordine P1..P6: Marco (palleggiatore) in P1
    order = _ids("Marco", "Simone", "Giacomo", "Andrea", "Davide", "Filippo")
    res = _ev(client, admin, mid, kind="lineup", court=order, libero=_ids("Stefano"), positions=True, serve=serve)
    assert res.status_code == 200, res.json
    return order, res.json


def test_rotation_follows_side_out(client, admin, seeded):
    mid = _live_match(client, admin)
    assert _ev(client, admin, mid, kind="lineup", court=_ids(*SIX[:5]), positions=True,
               serve="us").status_code == 400  # con le posizioni servono 6 giocatori
    assert _ev(client, admin, mid, kind="lineup", court=_ids(*SIX), positions=True).status_code == 400
    order, state = _positions_lineup(client, admin, mid, serve="us")
    assert state["positions"] and state["serving"] == "us" and state["server"] == order[0]

    # punto nostro mentre battiamo: niente rotazione
    state = _ev(client, admin, mid, kind="point_us", detail="ace", player_id=order[0]).json
    assert state["court"] == order and state["server"] == order[0]
    # punto loro: batte l'avversario, nessuno di noi in battuta
    state = _ev(client, admin, mid, kind="point_them", detail="opp_point").json
    assert state["serving"] == "them" and state["server"] is None and state["court"] == order
    # cambio palla: giriamo, P2 va a battere
    state = _ev(client, admin, mid, kind="point_us", detail="attack", player_id=order[3]).json
    assert state["court"] == order[1:] + order[:1] and state["server"] == order[1]
    # il cambio resta nella stessa posizione
    luca = _ids("Luca")[0]
    state = _ev(client, admin, mid, kind="sub", player_id=luca, player_out_id=order[0]).json
    assert state["court"][5] == luca

    rot = report.summary(db.session.get(Match, mid))["rotations"]
    # Marco in P1 per i primi due punti, poi in P6 (la sesta posizione) dopo il giro
    assert rot == [{"pos": "P1", "won": 2, "lost": 1, "receive": 1, "sideout": 1, "sideout_pct": 100}]


def test_next_set_suggests_same_positions_and_other_server(client, admin, seeded):
    mid = _live_match(client, admin)
    order, _ = _positions_lineup(client, admin, mid, serve="them")
    for _ in range(25):
        res = _ev(client, admin, mid, kind="point_us", detail="unknown")
    state = res.json
    assert state["current_set"] == 2 and not state["has_lineup"]
    assert state["suggested_lineup"]["positions"] is True and state["suggested_lineup"]["serve"] == "us"
    assert state["suggested_lineup"]["court"] == order


# ---------- campetto ----------

def test_court_arrows_only_when_enabled(client, admin, seeded):
    mid = _live_match(client, admin)
    order, _ = _positions_lineup(client, admin, mid)
    arrow = {"with_court": True, "from_zone": 4, "to_zone": 1}
    _ev(client, admin, mid, kind="point_us", detail="attack", player_id=order[3], **arrow)
    assert report.summary(db.session.get(Match, mid))["arrows"] == []  # campetto spento: freccia ignorata

    _features(client, admin, court=True)
    assert client.get(f"/api/scout/matches/{mid}", headers=admin).json["court_enabled"] is True
    assert _ev(client, admin, mid, kind="point_us", detail="attack", player_id=order[3],
               with_court=True, from_zone=9, to_zone=1).status_code == 400
    _ev(client, admin, mid, kind="point_us", detail="attack", player_id=order[3], **arrow)
    _ev(client, admin, mid, kind="rally", detail="attack", player_id=order[1], with_court=True, from_zone=2, to_zone=5)
    _ev(client, admin, mid, kind="point_them", detail="blocked", player_id=order[1], with_court=True,
        from_zone=2, to_zone=4)
    # avversari: formazione con i soli numeri e attacco del 7
    assert _ev(client, admin, mid, kind="opp_lineup", numbers=[7, 7]).status_code == 400
    assert _ev(client, admin, mid, kind="opp_lineup", numbers=[7, 10, 3, 1, 12, 4]).json["opp_court"][0] == 7
    _ev(client, admin, mid, kind="point_them", detail="opp_point", with_court=True, opp_number=7, from_zone=4, to_zone=6)
    _ev(client, admin, mid, kind="point_them", detail="opp_point", with_court=True, opp_number=10)  # senza freccia

    summary = report.summary(db.session.get(Match, mid))
    # frecce segnate a zone: disegnate dal centro delle zone
    assert [(a["name"], a["fundamental"], a["outcome"]) for a in summary["arrows"]] == [
        ("Andrea", "attack", "point"), ("Simone", "attack", "in_play"), ("Simone", "attack", "blocked")]
    first = summary["arrows"][0]
    assert first["fx"] < 0.5 and first["fy"] > 0.5 and first["ty"] < 0.5  # parte da sotto (zona 4), arriva sopra
    opp = summary["opponents"]
    assert opp["by_number"] == [{"number": 7, "points": 1}, {"number": 10, "points": 1}]
    assert len(opp["arrows"]) == 1 and opp["arrows"][0]["number"] == 7

    url = summary["opp_report_url"]
    assert url and client.get(url).headers["Content-Type"] == "application/pdf"
    assert client.get(url.split("?")[0] + "?k=sbagliata").status_code == 404
    main = client.get(report.report_path(db.session.get(Match, mid)))
    assert main.status_code == 200 and main.data.startswith(b"%PDF")


def test_dragged_arrows_for_attacks_and_serves(client, admin, seeded):
    from app.livescore import zone_of
    mid = _live_match(client, admin)
    _features(client, admin, court=True)
    order, state = _positions_lineup(client, admin, mid, serve="us")
    server = state["server"]
    drag = {"fx": 0.9, "fy": 1.08, "tx": 0.15, "ty": 0.1}  # battuta da dietro il fondo, lunga, in zona 1 loro
    # ace senza giocatore: va a chi è in P1
    res = _ev(client, admin, mid, kind="point_us", detail="ace", with_court=True, arrow=drag).json
    attack = {"fx": 0.2, "fy": 0.55, "tx": 0.85, "ty": 0.45}  # attacco corto, da zona 4 a zona 4 loro
    _ev(client, admin, mid, kind="point_us", detail="attack", player_id=order[3], with_court=True, arrow=attack)
    assert _ev(client, admin, mid, kind="point_us", detail="attack", player_id=order[3], with_court=True,
               arrow={"fx": 0.2, "fy": 3, "tx": 0.5, "ty": 0.2}).status_code == 400
    arrows = report.summary(db.session.get(Match, mid))["arrows"]
    assert [(a["player_id"], a["fundamental"], a["outcome"]) for a in arrows] == [
        (server, "serve", "point"), (order[3], "attack", "point")]
    assert (arrows[1]["fx"], arrows[1]["ty"]) == (0.2, 0.45)
    assert zone_of(0.2, 0.55) == 4 and zone_of(0.85, 0.45) == 4 and zone_of(0.15, 0.1) == 1


def test_serve_in_play_counted_automatically(client, admin, seeded):
    mid = _live_match(client, admin)
    order, state = _positions_lineup(client, admin, mid, serve="us")
    server = state["server"]
    stat = lambda pid: next(p for p in client.get(f"/api/scout/matches/{mid}", headers=admin).json["players"]
                            if p["id"] == pid)["stat"]
    # battiamo noi e lo scambio finisce con un attacco: la battuta di chi è in P1 è andata in campo
    _ev(client, admin, mid, kind="point_us", detail="attack", player_id=order[3])
    assert stat(server)["serves_in_play"] == 1
    # segnata a mano nello stesso scambio: non si conta due volte
    _ev(client, admin, mid, kind="rally", detail="serve", player_id=server)
    _ev(client, admin, mid, kind="point_us", detail="unknown")
    assert stat(server)["serves_in_play"] == 2
    # ace e battuta sbagliata non sono "in campo"; senza giocatore vanno a chi batte
    _ev(client, admin, mid, kind="point_us", detail="ace")
    s = stat(server)
    assert s["aces"] == 1 and s["serves_in_play"] == 2
    _ev(client, admin, mid, kind="point_them", detail="serve_error")
    assert stat(server)["serve_errors"] == 1
    # ora battono loro: nessuna battuta nostra contata
    _ev(client, admin, mid, kind="point_them", detail="opp_point")
    total = sum(p["stat"]["serves_in_play"] for p in client.get(f"/api/scout/matches/{mid}", headers=admin).json["players"])
    assert total == 2
