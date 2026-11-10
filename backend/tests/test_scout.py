from datetime import timedelta

import pytest

from conftest import future, register
from test_flow import _setup_match

from app.generator import load_history, usage_estimate
from app.livescore import validate_set_scores
from app.models import Match, Player, PlayerStat, db, utcnow


def _live_match(client, admin):
    """Partita pubblicata e già iniziata."""
    from app.models import Opponent
    opp = Opponent.query.first()
    if opp is None:
        match = _setup_match(client, admin)
    else:
        match = client.post("/api/admin/matches", headers=admin,
                            json={"opponent_id": opp.id, "starts_at": future(), "home": True}).json["match"]
    assert client.post(f"/api/admin/matches/{match['id']}/publish", headers=admin).status_code == 200
    db.session.get(Match, match["id"]).starts_at = utcnow() - timedelta(minutes=5)
    db.session.commit()
    return match["id"]


def _ev(client, headers, mid, **body):
    return client.post(f"/api/scout/matches/{mid}/events", headers=headers, json=body)


def _ids(*names):
    return [Player.query.filter_by(name=n).one().id for n in names]


SIX = ("Marco", "Andrea", "Simone", "Davide", "Giacomo", "Filippo")


def _lineup(client, headers, mid, names=SIX, libero=("Stefano",)):
    res = _ev(client, headers, mid, kind="lineup", court=_ids(*names), libero=_ids(*libero))
    assert res.status_code == 200, res.json
    return res


def _play_set(client, headers, mid, us, them, scorer="Andrea"):
    pid = _ids(scorer)[0]
    res = None
    # alterno i punti per non chiudere il set prima del dovuto
    a = b = 0
    while a < us or b < them:
        if a < us and (a - b < 1 or b >= them):
            res = _ev(client, headers, mid, kind="point_us", detail="attack", player_id=pid)
            a += 1
        else:
            res = _ev(client, headers, mid, kind="point_them", detail="opp_point")
            b += 1
        assert res.status_code == 200, res.json
    return res


def test_only_enabled_users_can_scout(client, admin, seeded):
    mid = _live_match(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    assert client.get("/api/scout/matches", headers=mario).status_code == 403

    uid = client.get("/api/me", headers=mario).json["user"]["id"]
    res = client.post(f"/api/admin/users/{uid}/scorer", headers=admin, json={"is_scorer": True})
    assert res.json["user"]["can_scout"] is True and res.json["user"]["is_admin"] is False
    listed = client.get("/api/scout/matches", headers=mario).json["matches"]
    assert [m["id"] for m in listed] == [mid] and listed[0]["can_scout"] is True
    assert client.get("/api/admin/matches", headers=mario).status_code == 403  # lo scout non è admin


def test_scout_not_before_kickoff(client, admin, seeded):
    match = _setup_match(client, admin)
    client.post(f"/api/admin/matches/{match['id']}/publish", headers=admin)
    res = _ev(client, admin, match["id"], kind="lineup", court=_ids(*SIX))
    assert res.status_code == 400 and "non è ancora iniziata" in res.json["error"]


def test_lineup_points_subs_and_undo(client, admin, seeded):
    mid = _live_match(client, admin)
    state = client.get(f"/api/scout/matches/{mid}", headers=admin).json
    assert state["has_lineup"] is False and len(state["suggested_lineup"]["court"]) <= 6

    # senza formazione non si segnano punti
    assert _ev(client, admin, mid, kind="point_us", detail="opp_error").status_code == 400
    _lineup(client, admin, mid)
    andrea, simone, matteo = _ids("Andrea", "Simone", "Matteo")

    assert _ev(client, admin, mid, kind="point_us", detail="ace", player_id=andrea).status_code == 200
    assert _ev(client, admin, mid, kind="point_us", detail="block", player_id=andrea).status_code == 200
    assert _ev(client, admin, mid, kind="point_us", detail="opp_error").status_code == 200
    assert _ev(client, admin, mid, kind="point_them", detail="serve_error", player_id=simone).status_code == 200
    assert _ev(client, admin, mid, kind="point_us", detail="attack").status_code == 400  # manca chi
    assert _ev(client, admin, mid, kind="point_us", detail="dunk", player_id=andrea).status_code == 400

    # cambio: entra Matteo per Simone
    assert _ev(client, admin, mid, kind="sub", player_id=matteo, player_out_id=andrea + 999).status_code == 400
    res = _ev(client, admin, mid, kind="sub", player_id=matteo, player_out_id=simone)
    assert res.status_code == 200
    assert matteo in res.json["court"] and simone not in res.json["court"]
    assert _ev(client, admin, mid, kind="sub", player_id=matteo, player_out_id=andrea).status_code == 400

    state = res.json
    assert state["sets"] == [[3, 1]] and state["totals"] == {"us": 3, "them": 1}
    a = next(p for p in state["players"] if p["id"] == andrea)["stat"]
    assert (a["points"], a["aces"], a["blocks"]) == (2, 1, 1)
    s = next(p for p in state["players"] if p["id"] == simone)["stat"]
    assert s["serve_errors"] == 1
    assert state["log"][0]["text"].startswith("Cambio: entra Matteo")
    assert db.session.get(Match, mid).status == "locked"  # il primo dato chiude le scommesse

    # annulla: via il cambio e poi l'errore in battuta
    res = client.delete(f"/api/scout/matches/{mid}/events/last", headers=admin)
    assert simone in res.json["court"]
    res = client.delete(f"/api/scout/matches/{mid}/events/last", headers=admin)
    assert res.json["sets"] == [[3, 0]]
    stat = PlayerStat.query.filter_by(match_id=mid, player_id=simone).one()
    assert stat.serve_errors == 0 and stat.played  # titolare: in campo comunque


def test_sets_close_automatically_and_match_ends(client, admin, seeded):
    mid = _live_match(client, admin)
    _lineup(client, admin, mid)
    res = _play_set(client, admin, mid, 25, 20)
    assert res.json["current_set"] == 2 and res.json["has_lineup"] is False
    assert res.json["sets"] == [[25, 20], [0, 0]]
    assert _ev(client, admin, mid, kind="point_us", detail="opp_error").status_code == 400  # serve la formazione

    _lineup(client, admin, mid)
    # ai vantaggi: 24-24 non chiude, 26-24 sì
    res = _play_set(client, admin, mid, 24, 24)
    assert res.json["current_set"] == 2
    _ev(client, admin, mid, kind="point_them", detail="opp_point")
    res = _ev(client, admin, mid, kind="point_them", detail="opp_point")
    assert res.json["sets"][1] == [24, 26] and res.json["current_set"] == 3

    for us, them in ((25, 15), (25, 23)):
        _lineup(client, admin, mid)
        res = _play_set(client, admin, mid, us, them)
    assert res.json["finished"] is True and (res.json["sets_won"], res.json["sets_lost"]) == (3, 1)
    assert _ev(client, admin, mid, kind="point_us", detail="opp_error").status_code == 400

    # i compagni vedono set per set
    mario = register(client, "mario@test.it", "Mario")
    live = client.get(f"/api/matches/{mid}", headers=mario).json
    assert live["match"]["set_scores"] == [[25, 20], [24, 26], [25, 15], [25, 23]]
    andrea = next(s for s in live["stats"] if s["name"] == "Andrea")
    assert andrea["points"] == 99 and andrea["sets_played"] == 4 and andrea["sets_started"] == 4

    # la giornata si chiude e le scommesse sui punti si decidono da sole
    detail = client.get(f"/api/admin/matches/{mid}", headers=admin).json
    assert detail["preview"] and detail["match"]["set_scores"]
    overrides = {k: "lost" for k, v in detail["preview"].items() if v == "pending"}
    assert client.post(f"/api/admin/matches/{mid}/settle", headers=admin, json={"overrides": overrides}).status_code == 200
    assert _ev(client, admin, mid, kind="point_us", detail="opp_error").status_code == 400


def test_partial_score_cannot_settle(client, admin, seeded):
    mid = _live_match(client, admin)
    _lineup(client, admin, mid)
    _play_set(client, admin, mid, 25, 10)
    assert client.get(f"/api/admin/matches/{mid}", headers=admin).json["preview"] == {}
    res = client.post(f"/api/admin/matches/{mid}/settle", headers=admin, json={})
    assert res.status_code == 400 and "finale" in res.json["error"]


def test_set_score_validation():
    assert validate_set_scores([[25, 20], [24, 26], [25, 15], [25, 23]]) == (3, 1)
    assert validate_set_scores([[25, 20], [25, 20], [10, 25], [20, 25], [15, 13]]) == (3, 2)
    for bad in ([[25, 24]], [[27, 24]], [[24, 20]], [[15, 10]], [[25, 20], [25, 20], [25, 20], [25, 20]]):
        with pytest.raises(ValueError):
            validate_set_scores(bad)


def test_starters_learned_from_lineups(client, admin, seeded):
    """Riccardo è segnato 'panchina' ma parte sempre titolare: l'app se ne accorge."""
    riccardo = Player.query.filter_by(name="Riccardo").one()
    assert usage_estimate(riccardo, load_history())["starter"] is False
    for _ in range(3):
        mid = _live_match(client, admin)
        for _ in range(3):
            _lineup(client, admin, mid, names=("Marco", "Andrea", "Riccardo", "Davide", "Giacomo", "Filippo"))
            _play_set(client, admin, mid, 25, 18)
        detail = client.get(f"/api/admin/matches/{mid}", headers=admin).json
        overrides = {k: "lost" for k, v in detail["preview"].items() if v == "pending"}
        assert client.post(f"/api/admin/matches/{mid}/settle", headers=admin,
                           json={"overrides": overrides}).status_code == 200
    est = usage_estimate(riccardo, load_history())
    assert est["starter"] is True and est["tracked_matches"] == 3
    simone = Player.query.filter_by(name="Simone").one()  # titolare a mano, mai schierato
    assert usage_estimate(simone, load_history())["starter"] is False


def test_coach_timeouts_and_subs(client, admin, seeded):
    from app.models import BetOption
    from app.settlement import evaluate
    coach = Player(name="Bertolini", role="A", usage="rotazione")
    db.session.add(coach)
    db.session.commit()
    mid = _live_match(client, admin)

    # l'allenatore non va in campo
    res = _ev(client, admin, mid, kind="lineup", court=_ids("Marco", "Andrea", "Simone", "Davide", "Giacomo") + [coach.id])
    assert res.status_code == 400
    _lineup(client, admin, mid)
    assert _ev(client, admin, mid, kind="sub", player_id=coach.id, player_out_id=_ids("Simone")[0]).status_code == 400

    assert _ev(client, admin, mid, kind="timeout").status_code == 200
    res = _ev(client, admin, mid, kind="timeout")
    assert res.json["set_timeouts"] == 2 and res.json["log"][0]["text"].startswith("Timeout")
    assert _ev(client, admin, mid, kind="timeout").status_code == 400  # massimo 2 per set
    _ev(client, admin, mid, kind="sub", player_id=_ids("Matteo")[0], player_out_id=_ids("Simone")[0])
    res = _ev(client, admin, mid, kind="card", player_id=coach.id)
    assert res.json["coach"] == "Bertolini" and res.json["subs"] == 1

    m = db.session.get(Match, mid)
    assert (m.subs, m.timeouts) == (1, 2)
    opt = lambda t, n: BetOption(template=t, threshold=n, label="x", odds=2)
    assert evaluate(opt("coach_timeouts_min", 2), m, {}) == "won"
    assert evaluate(opt("coach_subs_max", 0), m, {}) == "lost"
    m.timeouts = None
    assert evaluate(opt("coach_timeouts_max", 3), m, {}) == "pending"  # non registrati: decide l'admin


def test_card_types_and_timeout_callers(client, admin, seeded):
    mid = _live_match(client, admin)
    andrea, simone, marco = _ids("Andrea", "Simone", "Marco")
    # un giallo si può dare anche prima della formazione, un rosso no (vale un punto)
    assert _ev(client, admin, mid, kind="card", detail="yellow", player_id=marco).status_code == 200
    assert _ev(client, admin, mid, kind="card", detail="red", player_id=andrea).status_code == 400
    _lineup(client, admin, mid)

    res = _ev(client, admin, mid, kind="card", detail="red", player_id=andrea)
    assert res.status_code == 200 and res.json["sets"] == [[0, 1]]  # penalità: punto loro
    assert "punto agli avversari" in res.json["log"][0]["text"]
    res = _ev(client, admin, mid, kind="card", detail="expulsion", player_id=simone)
    s = next(p for p in res.json["players"] if p["id"] == simone)["stat"]
    assert s["yellow_card"] and s["red_card"] and res.json["sets"] == [[0, 1]]
    a = next(p for p in res.json["players"] if p["id"] == andrea)["stat"]
    assert a["red_card"] and not a["yellow_card"]
    assert _ev(client, admin, mid, kind="card", detail="purple", player_id=simone).status_code == 400

    # timeout: chi l'ha chiamato
    assert _ev(client, admin, mid, kind="timeout", detail="them").status_code == 200
    res = _ev(client, admin, mid, kind="timeout", detail="them")
    assert res.json["set_opp_timeouts"] == 2 and res.json["set_timeouts"] == 0
    assert _ev(client, admin, mid, kind="timeout", detail="them").status_code == 400
    assert _ev(client, admin, mid, kind="timeout", detail="player").status_code == 400  # manca chi
    res = _ev(client, admin, mid, kind="timeout", detail="player", player_id=marco)
    assert res.json["log"][0]["text"] == "Timeout nostro · Marco"
    res = _ev(client, admin, mid, kind="timeout", detail="coach")
    assert res.json["set_timeouts"] == 2 and res.json["timeouts"] == 1  # per le scommesse conta solo l'allenatore
    assert _ev(client, admin, mid, kind="timeout", detail="coach").status_code == 400

    # annullare il rosso toglie anche il punto
    for _ in range(6):
        res = client.delete(f"/api/scout/matches/{mid}/events/last", headers=admin)
    assert res.json["sets"] == [[0, 0]]
    stat = PlayerStat.query.filter_by(match_id=mid, player_id=andrea).one()
    assert stat.red_card is False


def test_manual_referto_keeps_scout_data(client, admin, seeded):
    """Dopo lo scout l'admin trova tutto nel referto; se lo risalva com'è, non si perde niente."""
    mid = _live_match(client, admin)
    andrea = _ids("Andrea")[0]
    _lineup(client, admin, mid)
    _ev(client, admin, mid, kind="card", detail="red", player_id=andrea)
    _ev(client, admin, mid, kind="timeout", detail="coach")
    for _ in range(3):
        _play_set(client, admin, mid, 25, 20)
        if not client.get(f"/api/scout/matches/{mid}", headers=admin).json["finished"]:
            _lineup(client, admin, mid)
    m = client.get(f"/api/admin/matches/{mid}", headers=admin).json["match"]
    assert m["set_scores"] == [[25, 21], [25, 20], [25, 20]] and m["timeouts"] == 1
    stats = [s for s in m["stats"]]
    body = {"sets_won": m["sets_won"], "sets_lost": m["sets_lost"], "stats": stats,
            "set_scores": m["set_scores"], "subs": m["subs"], "timeouts": m["timeouts"]}
    res = client.put(f"/api/admin/matches/{mid}/result", headers=admin, json=body)
    assert res.status_code == 200, res.json
    after = res.json["match"]
    a = next(s for s in after["stats"] if s["player_id"] == andrea)
    assert a["red_card"] and a["points"] == 75 and after["set_scores"] == m["set_scores"]


def test_fifth_set_ends_at_15(client, admin, seeded):
    mid = _live_match(client, admin)
    for us, them in ((25, 20), (20, 25), (25, 20), (20, 25)):
        _lineup(client, admin, mid)
        _play_set(client, admin, mid, us, them)
    _lineup(client, admin, mid)
    state = _play_set(client, admin, mid, 14, 13).json
    assert state["current_set"] == 5 and not state["finished"]
    # al quinto set si chiude a 15 (con 2 di scarto), non a 25
    andrea = _ids("Andrea")[0]
    state = _ev(client, admin, mid, kind="point_us", detail="attack", player_id=andrea).json
    assert state["sets"][-1] == [15, 13] and state["finished"] and (state["sets_won"], state["sets_lost"]) == (3, 2)
