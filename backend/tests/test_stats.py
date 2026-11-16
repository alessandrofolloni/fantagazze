"""Andamento della classifica, riepilogo di giornata, badge e record, classifiche squadra, backup."""
from app import publicid
import sqlite3

from conftest import register
from test_extras import _open, _opts, _settle

from app import create_app, stats
from app.config import TestConfig
from app.models import BetOption, Match, db


def _day(client, admin, users, win=True):
    """Una giornata: ognuno punta 100 su una scommessa libera che esce (o no)."""
    mid = _open(client, admin)
    opt = BetOption(match_id=mid, template="custom", label=f"libera {mid}", odds=9.0)
    db.session.add(opt)
    db.session.commit()
    for h, stake in users:
        assert client.post("/api/bets", headers=h, json={"option_id": opt.id, "stake": stake}).status_code == 201
    _settle(client, admin, mid, force={str(opt.id): "won" if win else "lost"})
    return mid


def test_history_recap_badges(client, admin, seeded):
    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")
    client.put("/api/matches/0/prediction", headers=mario, json={})  # partita inesistente: 404, non rompe niente
    m1 = _day(client, admin, [(mario, 500)], win=True)  # Mario vince 4500 a quota 9 con 500 puntati
    _day(client, admin, [(luigi, 100)], win=False)

    hist = client.get("/api/leaderboard/history", headers=mario).json
    assert len(hist["matchdays"]) == 2
    totals = {u["name"]: u["totals"] for u in hist["users"]}
    # il bonus di giornata va solo a chi ha giocato quella giornata
    assert totals["Mario"][0] == 1000 - 500 + 4500 + 100 and totals["Luigi"][1] == 1000 - 100 + 100

    recap = client.get(f"/api/matches/{m1}/recap", headers=mario).json
    assert recap["me"]["won"] == 1 and recap["me"]["net"] == 4000 and recap["me"]["rank_after"] == 1
    assert recap["best"]["name"] == "Mario" and recap["lucky"]["odds"] == 9.0

    rec = client.get("/api/records", headers=mario).json
    mine = {b["name"] for b in rec["badges"][publicid.of(2)]}
    assert {"Kamikaze", "Colpo grosso", "Re della giornata"} <= mine
    assert rec["records"][0]["who"] == "Mario"
    assert client.get(f"/api/matches/{_open(client, admin)}/recap", headers=mario).status_code == 404


def test_team_rankings(client, admin, seeded):
    from test_report import _scouted_match
    _scouted_match(client, admin)
    ranks = {r["key"]: r for r in client.get("/api/team/rankings", headers=admin).json["rankings"]}
    assert ranks["points"]["total"][0]["name"] == "Andrea"
    assert ranks["points"]["per_set"][0]["value"] == 25.0
    assert ranks["aces"]["total"][0]["name"] == "Andrea" and ranks["aces"]["per_set"][0]["value"] == 1.0
    # errori: vince chi ne fa meno
    errors = ranks["errors"]["per_set"]
    assert ranks["errors"]["more_is_better"] is False
    assert errors[0]["value"] == 0 and errors[-1]["value"] >= errors[0]["value"]
    assert {"attack_errors", "other_errors", "attack"} <= set(ranks)
    assert "blocks" not in ranks  # nessuno ha fatto muri: classifica vuota, non si mostra


def test_manual_sets_played_used_per_set(client, admin, seeded):
    from test_scout import _ids, _live_match
    mid = _live_match(client, admin)
    andrea, simone = _ids("Andrea", "Simone")
    rows = [{"player_id": andrea, "played": True, "attack": 10, "aces": 6, "blocks": 0, "sets_played": 3},
            {"player_id": simone, "played": True, "attack": 10, "aces": 4, "blocks": 0, "sets_played": 4}]
    res = client.put(f"/api/admin/matches/{mid}/result", headers=admin, json={"sets_won": 3, "sets_lost": 1, "stats": rows})
    assert res.status_code == 200, res.json
    assert {s["player_id"]: s["sets_played"] for s in res.json["match"]["stats"]}[andrea] == 3
    bad = [{**rows[0], "sets_played": 7}]
    assert client.put(f"/api/admin/matches/{mid}/result", headers=admin,
                      json={"sets_won": 3, "sets_lost": 1, "stats": bad}).status_code == 400
    client.put(f"/api/admin/matches/{mid}/result", headers=admin, json={"sets_won": 3, "sets_lost": 1, "stats": rows})
    ranks = {r["key"]: r for r in client.get("/api/team/rankings", headers=admin).json["rankings"]}
    per_set = {x["name"]: x["value"] for x in ranks["aces"]["per_set"]}
    assert per_set == {"Andrea": 2.0, "Simone": 1.0}  # 6 ace in 3 set contro 4 ace in 4 set


def test_backup_downloads_a_copy(tmp_path):
    db_file = tmp_path / "vero.db"

    class FileConfig(TestConfig):
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{db_file}"

    app = create_app(FileConfig)
    with app.app_context():
        client = app.test_client()
        admin = register(client, "admin@test.it", "Admin")
        mario = register(client, "mario@test.it", "Mario")
        assert client.get("/api/admin/backup", headers=mario).status_code == 403
        res = client.get("/api/admin/backup", headers=admin)
        assert res.status_code == 200 and "fantagazze-backup" in res.headers["Content-Disposition"]
        copy = tmp_path / "copia.db"
        copy.write_bytes(res.data)
        names = [r[0] for r in sqlite3.connect(copy).execute("select name from user order by id")]
        assert names == ["Admin", "Mario"]
        db.session.remove()


def test_twenty_achievements_with_progress(client, admin, seeded):
    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")
    data = client.get("/api/achievements", headers=mario).json
    assert len(data["achievements"]) == len(stats.ACHIEVEMENTS) == 32 and data["unlocked"] == 0
    _day(client, admin, [(mario, 500), (luigi, 100)], win=True)  # quota 9: vinta da entrambi
    data = client.get("/api/achievements", headers=mario).json
    got = {a["key"]: a for a in data["achievements"]}
    for key in ("first_bet", "first_win", "lucky_8", "kamikaze", "rich", "golden_day", "king", "top"):
        assert got[key]["unlocked"], key
    assert not got["lucky_20"]["unlocked"] and not got["exact_1"]["unlocked"]
    assert got["bets_25"]["progress"] == 1 and got["bets_25"]["target"] == 25
    assert got["first_win"]["unlocked_by"] == 2 and data["players"] == 3
    assert len({a["key"] for a in data["achievements"]}) == 32


def test_starter_share_only_from_scouted_lineups(client, admin, seeded):
    """Con il solo referto a mano (che ha i set giocati) non si sa chi è partito titolare: niente percentuale,
    non uno 0% sbagliato."""
    from test_extras import _open, _settle
    from app.models import Player
    mid = _open(client, admin)
    andrea = Player.query.filter_by(name="Andrea").one()
    from app.models import Match
    from datetime import timedelta
    from app.models import utcnow
    db.session.get(Match, mid).starts_at = utcnow() - timedelta(minutes=5)
    db.session.commit()
    row = {"player_id": andrea.id, "played": True, "points": 16, "aces": 2, "blocks": 0, "sets_played": 3}
    res = client.put(f"/api/admin/matches/{mid}/result", headers=admin, json={
        "sets_won": 3, "sets_lost": 0, "stats": [row], "set_scores": [[25, 20], [25, 20], [25, 20]]})
    assert res.status_code == 200, res.json
    summary = client.get(f"/api/players/{andrea.id}", headers=admin).json["summary"]
    assert summary["sets"] == 3 and summary["starter_share"] is None
