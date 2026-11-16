"""Multiple e pronostici del risultato esatto."""
from datetime import timedelta

from conftest import register
from test_flow import SETS_3_1, _setup_match

from app.models import BetOption, Match, Multiple, db, utcnow


def _open(client, admin):
    """Partita pubblicata e aperta (riusa l'avversario se c'è già)."""
    from conftest import future
    from app.models import Opponent
    opp = Opponent.query.first()
    if opp is None:
        match = _setup_match(client, admin)
    else:
        match = client.post("/api/admin/matches", headers=admin,
                            json={"opponent_id": opp.id, "starts_at": future(), "home": True}).json["match"]
    client.post(f"/api/admin/matches/{match['id']}/publish", headers=admin)
    return match["id"]


def _opts(mid, *templates):
    out = []
    for t in templates:
        out.append(BetOption.query.filter_by(match_id=mid, template=t).first()
                   or BetOption(match_id=mid, template=t, label=f"prova {t}", odds=2.0, threshold=1))
    for o in out:
        if not o.id:
            db.session.add(o)
    db.session.commit()
    return out


def _settle(client, admin, mid, won=3, lost=1, force=None):
    db.session.get(Match, mid).starts_at = utcnow() - timedelta(minutes=5)
    db.session.commit()
    sets = SETS_3_1 if (won, lost) == (3, 1) else [[25, 20], [25, 20], [25, 20]]
    client.put(f"/api/admin/matches/{mid}/result", headers=admin,
               json={"sets_won": won, "sets_lost": lost, "stats": [], "set_scores": sets, "subs": 4, "timeouts": 2})
    detail = client.get(f"/api/admin/matches/{mid}", headers=admin).json
    overrides = {k: "lost" for k, v in detail["preview"].items() if v == "pending"}
    overrides.update(force or {})
    res = client.post(f"/api/admin/matches/{mid}/settle", headers=admin, json={"overrides": overrides})
    assert res.status_code == 200, res.json


def test_multiple_rules_and_odds(client, admin, seeded):
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    a, b, c = _opts(mid, "custom", "team_aces_min", "win")
    win3 = _opts(mid, "win_3_0")[0]
    post = lambda ids, stake=100: client.post("/api/multiples", headers=mario, json={"option_ids": ids, "stake": stake})
    assert post([a.id]).status_code == 400  # almeno 2
    assert post([a.id, a.id]).status_code == 400
    assert post([c.id, win3.id]).status_code == 400  # due risultati insieme
    assert post([a.id, b.id], stake=5).status_code == 400
    res = post([a.id, b.id, c.id])
    assert res.status_code == 201, res.json
    expected = round(min(a.odds * b.odds * c.odds, 500), 2)
    assert res.json["multiple"]["odds"] == expected and res.json["balance"] == 900
    board = {r["name"]: r for r in client.get("/api/leaderboard", headers=mario).json["leaderboard"]}
    assert board["Mario"]["in_play"] == 100 and board["Mario"]["total"] == 1000  # la multipla conta come in gioco
    mine = client.get("/api/bets/mine", headers=mario).json["multiples"]
    assert len(mine) == 1 and len(mine[0]["legs"]) == 3


def test_multiple_wins_loses_or_is_refunded(client, admin, seeded):
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")
    a, b = _opts(mid, "custom", "team_aces_min")
    c = BetOption(match_id=mid, template="custom", label="seconda libera", odds=3.0)
    db.session.add(c)
    db.session.commit()
    client.post("/api/multiples", headers=mario, json={"option_ids": [a.id, c.id], "stake": 100})
    client.post("/api/multiples", headers=luigi, json={"option_ids": [a.id, b.id], "stake": 100})
    # a vinta, c nulla (conta 1), b persa
    _settle(client, admin, mid, force={str(a.id): "won", str(c.id): "void", str(b.id): "lost"})
    m_mario = Multiple.query.filter_by(user_id=2).one()
    assert m_mario.status == "won" and m_mario.payout == round(100 * a.odds)
    assert Multiple.query.filter_by(user_id=3).one().status == "lost"
    bonus = 100
    assert client.get("/api/me", headers=mario).json["user"]["balance"] == 900 + round(100 * a.odds) + bonus


def test_regenerating_refunds_multiples(client, admin, seeded):
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    ids = [o["id"] for o in client.get(f"/api/matches/{mid}", headers=mario).json["options"][:2]]
    client.post("/api/multiples", headers=mario, json={"option_ids": ids, "stake": 200})
    res = client.post(f"/api/admin/matches/{mid}/generate", headers=admin, json={})
    assert res.json["refunded"] >= 1 and Multiple.query.count() == 0
    assert client.get("/api/me", headers=mario).json["user"]["balance"] == 1000


def test_exact_prediction(client, admin, seeded, app):
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")
    put = lambda h, w, l: client.put(f"/api/matches/{mid}/prediction", headers=h, json={"sets_won": w, "sets_lost": l})
    assert put(mario, 3, 3).status_code == 400 and put(mario, 2, 1).status_code == 400
    assert put(mario, 3, 0).status_code == 200 and put(mario, 3, 1).status_code == 200  # si può cambiare
    assert put(luigi, 1, 3).status_code == 200
    detail = client.get(f"/api/matches/{mid}", headers=mario).json["prediction"]
    assert detail["mine"] == "3-1" and detail["all"] is None  # gli altri si vedono a scommesse chiuse
    _settle(client, admin, mid, 3, 1)
    assert put(mario, 3, 2).status_code == 400  # chiuso
    detail = client.get(f"/api/matches/{mid}", headers=mario).json["prediction"]
    assert detail["correct"] is True and {p["name"]: p["correct"] for p in detail["all"]} == {"Mario": True, "Luigi": False}
    prize = app.config["PREDICTION_PRIZE"]
    assert client.get("/api/me", headers=mario).json["user"]["balance"] == 1000 + prize + 100
    assert client.get("/api/me", headers=luigi).json["user"]["balance"] == 1000 + 100


def test_bonus_only_for_who_took_part(client, admin, seeded):
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")  # gioca
    luigi = register(client, "luigi@test.it", "Luigi")  # solo pronostico (gratis): partecipa
    anna = register(client, "anna@test.it", "Anna")  # non fa niente
    opt = client.get(f"/api/matches/{mid}", headers=mario).json["options"][0]["id"]
    client.post("/api/bets", headers=mario, json={"option_id": opt, "stake": 100})
    client.put(f"/api/matches/{mid}/prediction", headers=luigi, json={"sets_won": 0, "sets_lost": 3})
    _settle(client, admin, mid, force={str(opt): "lost"})
    me = lambda h: client.get("/api/me", headers=h).json["user"]["balance"]
    assert me(mario) == 1000 - 100 + 100 and me(luigi) == 1000 + 100 and me(anna) == 1000


def test_admin_fixes_odds_after_publish_and_refunds(client, admin, seeded):
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")
    win3, other, extra = _opts(mid, "win_3_0", "team_aces_min", "custom")
    win3.odds = 19.0
    db.session.commit()
    # Mario gioca la singola, Luigi la multipla (la stessa quota non va in singola e in multipla insieme)
    assert client.post("/api/bets", headers=mario, json={"option_id": win3.id, "stake": 100}).status_code == 201
    assert client.post("/api/multiples", headers=luigi,
                       json={"option_ids": [win3.id, other.id], "stake": 100}).status_code == 201
    assert client.post("/api/bets", headers=mario, json={"option_id": extra.id, "stake": 50}).status_code == 201
    assert client.get("/api/me", headers=mario).json["user"]["balance"] == 850

    res = client.put(f"/api/admin/options/{win3.id}", headers=admin, json={"odds": 8, "label": "non cambia"})
    assert res.status_code == 200, res.json
    assert res.json["option"]["odds"] == 8 and res.json["refunded"] == 2
    assert res.json["option"]["label"] != "non cambia"  # dopo la pubblicazione si cambia solo la quota
    # rimborsate singola e multipla, la giocata sull'altra scommessa resta
    assert client.get("/api/me", headers=mario).json["user"]["balance"] == 950
    assert client.get("/api/me", headers=luigi).json["user"]["balance"] == 1000
    assert Multiple.query.count() == 0
    # si può rigiocare alla quota nuova
    bet = client.post("/api/bets", headers=mario, json={"option_id": win3.id, "stake": 100}).json
    assert bet["bet"]["odds"] == 8
    # stessa quota: nessun rimborso
    assert client.put(f"/api/admin/options/{win3.id}", headers=admin, json={"odds": 8}).json["refunded"] == 0
    assert client.put(f"/api/admin/options/{win3.id}", headers=admin, json={"odds": "x"}).status_code == 400

    _settle(client, admin, mid)
    assert client.put(f"/api/admin/options/{win3.id}", headers=admin, json={"odds": 5}).status_code == 400


def test_dinner_needs_enough_bets_and_matches(client, admin, seeded, app):
    app.config["PRIZE_MIN_BETS"] = 3
    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")
    mids = []
    for _ in range(2):
        mid = _open(client, admin)
        a, b, c = _opts(mid, "custom", "team_aces_min", "win")
        # Mario gioca poco ma vince grosso; Luigi gioca entrambe le giornate
        if not mids:
            client.post("/api/bets", headers=mario, json={"option_id": c.id, "stake": 400})
        for o in (a, b):
            client.post("/api/bets", headers=luigi, json={"option_id": o.id, "stake": 10})
        _settle(client, admin, mid, force={str(c.id): "won"})
        mids.append(mid)
    board = client.get("/api/leaderboard", headers=luigi).json
    rows = {r["name"]: r for r in board["leaderboard"]}
    assert board["prize"] == {"min_bets": 3, "min_matches": 1, "settled_matches": 2}
    assert rows["Mario"]["rank"] == 1 and rows["Mario"]["eligible"] is False and rows["Mario"]["prize_bets"] == 1
    assert rows["Luigi"]["eligible"] is True and rows["Luigi"]["prize_matches"] == 2
    assert client.get("/api/rules", headers=admin).json["prize_min_bets"] == 3


def test_change_and_cancel_bets_until_kickoff(client, admin, seeded):
    from app.models import Bet
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")
    a, b, c = _opts(mid, "custom", "team_aces_min", "win")
    bal = lambda: client.get("/api/me", headers=mario).json["user"]["balance"]
    bet = client.post("/api/bets", headers=mario, json={"option_id": a.id, "stake": 100}).json["bet"]
    assert bet["editable"] is True
    # cambio puntata: in su, in giù, con la quota attuale
    a.odds = 3.0
    db.session.commit()
    res = client.put(f"/api/bets/{bet['id']}", headers=mario, json={"stake": 250})
    assert res.status_code == 200 and res.json["bet"]["stake"] == 250 and res.json["bet"]["odds"] == 3.0
    assert bal() == 750
    assert client.put(f"/api/bets/{bet['id']}", headers=mario, json={"stake": 50}).json["balance"] == 950
    assert client.put(f"/api/bets/{bet['id']}", headers=mario, json={"stake": 5000}).status_code == 400
    assert client.put(f"/api/bets/{bet['id']}", headers=mario, json={"stake": 1}).status_code == 400
    assert bal() == 950
    # solo le proprie
    assert client.delete(f"/api/bets/{bet['id']}", headers=luigi).status_code == 400
    assert client.delete(f"/api/bets/{bet['id']}", headers=mario).json["balance"] == 1000
    assert Bet.query.count() == 0
    # si può rigiocare la stessa scommessa dopo averla cancellata
    bet = client.post("/api/bets", headers=mario, json={"option_id": a.id, "stake": 100}).json["bet"]
    multi = client.post("/api/multiples", headers=mario, json={"option_ids": [b.id, c.id], "stake": 100}).json["multiple"]
    assert multi["editable"] is True
    assert client.delete(f"/api/multiples/{multi['id']}", headers=luigi).status_code == 400
    assert client.delete(f"/api/multiples/{multi['id']}", headers=mario).json["balance"] == 900
    multi = client.post("/api/multiples", headers=mario, json={"option_ids": [b.id, c.id], "stake": 100}).json["multiple"]
    # a partita iniziata è tutto bloccato
    db.session.get(Match, mid).starts_at = utcnow() - timedelta(minutes=1)
    db.session.commit()
    assert client.put(f"/api/bets/{bet['id']}", headers=mario, json={"stake": 200}).status_code == 400
    assert client.delete(f"/api/bets/{bet['id']}", headers=mario).status_code == 400
    assert client.delete(f"/api/multiples/{multi['id']}", headers=mario).status_code == 400
    mine = client.get("/api/bets/mine", headers=mario).json
    assert mine["bets"][0]["editable"] is False and mine["multiples"][0]["editable"] is False
    assert bal() == 800


def test_super_multiple_up_to_ten_legs(client, admin, seeded, app):
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    opts = [BetOption(match_id=mid, template="custom", label=f"libera {i}", odds=2.0) for i in range(11)]
    db.session.add_all(opts)
    db.session.commit()
    ids = [o.id for o in opts]
    post = lambda legs: client.post("/api/multiples", headers=mario, json={"option_ids": legs, "stake": 10})
    assert post(ids).status_code == 400  # 11 sono troppe
    res = post(ids[:10])
    assert res.status_code == 201, res.json
    assert res.json["multiple"]["odds"] == 500  # 2^10 = 1024, con il tetto a 500
    assert post(ids[:5]).json["multiple"]["odds"] == 32
    rules = client.get("/api/rules", headers=admin).json
    assert (rules["multiple_max_legs"], rules["super_multiple_legs"], rules["multiple_max_odds"]) == (10, 5, 500)


def test_correct_settled_referto_moves_only_the_difference(client, admin, seeded):
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")
    win, custom, aces = _opts(mid, "win", "custom", "team_aces_min")
    client.post("/api/bets", headers=mario, json={"option_id": win.id, "stake": 100})  # vinciamo
    client.post("/api/bets", headers=luigi, json={"option_id": custom.id, "stake": 100})  # a mano: persa
    client.post("/api/multiples", headers=mario, json={"option_ids": [win.id, custom.id], "stake": 50})
    client.put(f"/api/matches/{mid}/prediction", headers=luigi, json={"sets_won": 3, "sets_lost": 1})
    _settle(client, admin, mid, 3, 1)
    bal = lambda h: client.get("/api/me", headers=h).json["user"]["balance"]
    m0, l0 = bal(mario), bal(luigi)
    # senza conferma la giornata chiusa non si tocca
    body = {"sets_won": 1, "sets_lost": 3, "stats": [], "set_scores": [[20, 25], [25, 20], [20, 25], [20, 25]]}
    assert client.put(f"/api/admin/matches/{mid}/result", headers=admin, json=body).status_code == 400
    res = client.put(f"/api/admin/matches/{mid}/result", headers=admin, json={**body, "correct_settled": True})
    assert res.status_code == 200, res.json
    assert db.session.get(Match, mid).status == "settled"
    # risultato ribaltato e la scommessa a mano ora vinta
    res = client.post(f"/api/admin/matches/{mid}/resettle", headers=admin,
                      json={"overrides": {str(custom.id): "won", str(aces.id): "lost"}})
    assert res.status_code == 200, res.json
    assert res.json["changes"]["options"] >= 2
    win_pay, custom_pay = round(100 * win.odds), round(100 * custom.odds)
    # Mario: restituisce la vincita di "vinciamo"; la multipla resta persa (ora per "vinciamo")
    assert bal(mario) == m0 - win_pay
    # Luigi: vince la scommessa a mano, perde il premio del pronostico (non era 3-1)
    from flask import current_app
    assert bal(luigi) == l0 + custom_pay - current_app.config["PREDICTION_PRIZE"]
    # ricalcolare di nuovo senza cambiamenti non sposta niente
    again = client.post(f"/api/admin/matches/{mid}/resettle", headers=admin,
                        json={"overrides": {str(custom.id): "won", str(aces.id): "lost"}}).json["changes"]
    assert again == {"options": 0, "moved": 0} and bal(mario) == m0 - win_pay


def test_admin_deletes_a_player(client, admin, seeded):
    """Un giocatore si elimina per sempre: sparisce dalla rosa e le giocate aperte su di lui vengono rimborsate."""
    from app.models import Player
    mid = _open(client, admin)
    victim = Player.query.filter(Player.id.in_([o.player_id for o in BetOption.query.filter_by(match_id=mid)
                                                if o.player_id])).first()
    assert victim is not None
    assert client.delete(f"/api/admin/players/{victim.id}", headers=admin).status_code == 200
    assert db.session.get(Player, victim.id) is None
    assert not BetOption.query.filter_by(player_id=victim.id).count()
    assert client.delete(f"/api/admin/players/{victim.id}", headers=admin).status_code == 404


def test_player_link_and_my_stats(client, admin, seeded):
    """L'admin collega un utente a un giocatore: «Le mie statistiche» legge la sua scheda, mai quella di altri."""
    from test_flow import SETS_3_1

    from app.models import Player
    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")
    fan = register(client, "fan@test.it", "Fan")
    mid = _open(client, admin)
    a, b = Player.query.filter(Player.role != "A").order_by(Player.id).limit(2).all()
    link = lambda who, pid: client.post(f"/api/admin/users/{who}/player", headers=admin, json={"player_id": pid})
    me = lambda h: client.get("/api/me", headers=h).json["user"]
    mario_id, luigi_id = me(mario)["id"], me(luigi)["id"]

    assert link(mario_id, a.id).status_code == 200
    assert me(mario)["player_id"] == a.id
    # un giocatore si collega a un solo utente
    res = link(luigi_id, a.id)
    assert res.status_code == 400 and "già collegata" in res.json["error"]
    assert me(luigi)["player_id"] is None and me(fan)["player_id"] is None
    # solo l'admin collega
    assert client.post(f"/api/admin/users/{luigi_id}/player", headers=mario, json={"player_id": b.id}).status_code == 403

    client.post(f"/api/admin/matches/{mid}/lock", headers=admin)
    stats = [{"player_id": a.id, "played": True, "points": 7, "aces": 2}, {"player_id": b.id, "played": True, "points": 1}]
    res = client.put(f"/api/admin/matches/{mid}/result", headers=admin,
                     json={"sets_won": 3, "sets_lost": 1, "stats": stats, "set_scores": SETS_3_1, "subs": 2, "timeouts": 1})
    assert res.status_code == 200, res.json
    mine = client.get(f"/api/players/{me(mario)['player_id']}", headers=mario).json
    assert mine["player"]["id"] == a.id and mine["summary"]["totals"]["points"] == 7

    # scollegato, la sezione non c'è più; e il giocatore è di nuovo libero
    assert link(mario_id, None).status_code == 200 and me(mario)["player_id"] is None
    assert link(luigi_id, a.id).status_code == 200
    # eliminando il giocatore il collegamento sparisce, senza errori
    assert client.delete(f"/api/admin/players/{a.id}", headers=admin).status_code == 200
    assert me(luigi)["player_id"] is None


def test_single_and_multiple_never_share_an_option(client, admin, seeded):
    """Una scommessa o è in una multipla o è giocata da sola: mai tutte e due, in nessun ordine."""
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    a, b, c = _opts(mid, "custom", "team_aces_min", "win")
    single = lambda o, h=mario: client.post("/api/bets", headers=h, json={"option_id": o.id, "stake": 50})
    multi = lambda ids: client.post("/api/multiples", headers=mario, json={"option_ids": [o.id for o in ids], "stake": 100})
    detail = lambda: {o["id"]: o for o in client.get(f"/api/matches/{mid}", headers=mario).json["options"]}
    assert not any(o["in_multiple"] for o in detail().values())
    # multipla prima: la singola sulle stesse scommesse è rifiutata, quella su un'altra no
    m = multi([a, b])
    assert m.status_code == 201
    assert single(a).status_code == 400 and single(b).status_code == 400
    assert detail()[a.id]["in_multiple"] and detail()[b.id]["in_multiple"] and not detail()[c.id]["in_multiple"]
    assert single(c).status_code == 201
    # singola prima: la multipla con quella scommessa è rifiutata
    assert multi([c, a]).status_code == 400
    # annullando la multipla (fino all'inizio) le scommesse tornano libere
    assert client.delete(f"/api/multiples/{m.json['multiple']['id']}", headers=mario).status_code == 200
    assert not detail()[a.id]["in_multiple"]
    assert single(a).status_code == 201
    # un altro utente non è toccato dalla multipla di Mario
    luigi = register(client, "luigi@test.it", "Luigi")
    assert single(b, luigi).status_code == 201


def _old_plays(mario, mid):
    """Giocate «vecchie», fatte quando la regola non c'era: si inseriscono direttamente nel database."""
    from app.models import Bet, Multiple, MultipleLeg, User
    uid = User.query.filter_by(email="mario@test.it").first().id
    a, b, c = _opts(mid, "custom", "team_aces_min", "win")
    return uid, a, b, c, Bet, Multiple, MultipleLeg


def test_check_cancels_old_dangerous_plays_and_notifies(client, admin, seeded, monkeypatch):
    from datetime import timedelta
    from app import checks, push
    from app.models import Match, User, utcnow
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    uid, a, b, c, Bet, Multiple, MultipleLeg = _old_plays(mario, mid)
    user = db.session.get(User, uid)
    user.balance = 1000
    now = utcnow()
    # singola su a (prima) e multipla [a, b] (dopo): la stessa scommessa due volte
    db.session.add(Bet(user_id=uid, option_id=a.id, stake=100, odds=2.0, created_at=now - timedelta(minutes=5)))
    m = Multiple(user_id=uid, stake=200, odds=4.0, created_at=now, legs=[MultipleLeg(option_id=a.id, odds=2.0),
                                                                           MultipleLeg(option_id=b.id, odds=2.0)])
    db.session.add(m)
    # una multipla con due scommesse sul risultato della stessa partita
    win3 = _opts(mid, "win_3_0")[0]
    m2 = Multiple(user_id=uid, stake=50, odds=4.0, legs=[MultipleLeg(option_id=c.id, odds=2.0),
                                                         MultipleLeg(option_id=win3.id, odds=2.0)])
    db.session.add(m2)
    db.session.commit()
    sent = []
    monkeypatch.setattr(push, "send", lambda ids, title, body, url="/": sent.append((ids, title, body)) or 1)
    problems = checks.find()
    assert {(p["kind"], p["id"]) for p in problems} == {("multiple", m.id), ("multiple", m2.id)}  # annulla la giocata fatta dopo
    assert all(p["open"] for p in problems)
    before = db.session.get(User, uid).balance
    done, manual = checks.apply(problems)
    assert len(done) == 2 and not manual
    assert db.session.get(User, uid).balance == before + 200 + 50  # punti restituiti
    assert Multiple.query.count() == 0 and Bet.query.filter_by(user_id=uid).count() == 1  # resta la singola
    assert sent and sent[0][0] == [uid] and "annullat" in sent[0][1].lower()
    assert checks.find() == []  # di nuovo pulito: non fa niente la seconda volta
    # ora si può rifare la multipla con un'altra scommessa, mai con quella già giocata da sola
    assert client.post("/api/multiples", headers=mario, json={"option_ids": [a.id, b.id], "stake": 50}).status_code == 400
    assert client.post("/api/multiples", headers=mario, json={"option_ids": [b.id, c.id], "stake": 50}).status_code == 201


def test_check_reports_but_keeps_plays_of_started_matches(client, admin, seeded):
    from datetime import timedelta
    from app import checks
    from app.models import Match, User, utcnow
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    uid, a, b, c, Bet, Multiple, MultipleLeg = _old_plays(mario, mid)
    db.session.add(Bet(user_id=uid, option_id=a.id, stake=100, odds=2.0, created_at=utcnow() - timedelta(minutes=5)))
    db.session.add(Multiple(user_id=uid, stake=200, odds=4.0, legs=[MultipleLeg(option_id=a.id, odds=2.0),
                                                                    MultipleLeg(option_id=b.id, odds=2.0)]))
    db.session.commit()
    db.session.get(Match, mid).starts_at = utcnow() - timedelta(minutes=5)  # partita già iniziata
    db.session.commit()
    problems = checks.find()
    assert len(problems) == 1 and not problems[0]["open"]
    balance = db.session.get(User, uid).balance
    done, manual = checks.apply(problems)
    assert done == [] and len(manual) == 1 and db.session.get(User, uid).balance == balance  # non si tocca niente
    assert Multiple.query.count() == 1


def test_check_command_runs_clean_and_applies(app, client, admin, seeded, monkeypatch):
    """Il comando usato da installa.sh: senza problemi non fa niente, con --applica annulla e lo scrive."""
    from datetime import timedelta
    from app import push
    from app.models import Bet, Multiple, MultipleLeg, User, utcnow
    mid = _open(client, admin)
    register(client, "mario@test.it", "Mario")
    runner = app.test_cli_runner()
    assert "Nessuna giocata da correggere" in runner.invoke(args=["controlla-giocate", "--applica"]).output
    uid, a, b, c, *_ = _old_plays(None, mid)
    db.session.add(Bet(user_id=uid, option_id=a.id, stake=100, odds=2.0, created_at=utcnow() - timedelta(minutes=5)))
    db.session.add(Multiple(user_id=uid, stake=200, odds=4.0, legs=[MultipleLeg(option_id=a.id, odds=2.0),
                                                                    MultipleLeg(option_id=b.id, odds=2.0)]))
    db.session.commit()
    monkeypatch.setattr(push, "send", lambda *x, **k: 1)
    out = runner.invoke(args=["controlla-giocate"]).output  # anteprima: non cambia niente
    assert "annullabile" in out and Multiple.query.count() == 1
    out = runner.invoke(args=["controlla-giocate", "--applica"]).output
    assert "Annullate 1" in out and Multiple.query.count() == 0


def test_win_packs_are_given_once_per_won_bet_even_after_a_correction(client, admin, seeded, monkeypatch):
    """Una bustina per ogni giocata vinta; se manca (o dopo un ricalcolo che fa vincere qualcuno) il controllo la dà, una volta sola."""
    from app import push, stickers
    from app.models import Bet, Pack, User
    monkeypatch.setattr(push, "send", lambda *a, **k: 1)
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")
    a, b = _opts(mid, "custom", "team_aces_min")
    assert client.post("/api/bets", headers=mario, json={"option_id": a.id, "stake": 50}).status_code == 201
    assert client.post("/api/bets", headers=luigi, json={"option_id": a.id, "stake": 50}).status_code == 201
    assert client.post("/api/bets", headers=mario, json={"option_id": b.id, "stake": 50}).status_code == 201
    _settle(client, admin, mid, force={str(a.id): "won", str(b.id): "lost"})
    win = lambda email: Pack.query.filter_by(user_id=User.query.filter_by(email=email).first().id, reason="win").count()
    assert win("mario@test.it") == 1 and win("luigi@test.it") == 1  # una per scommessa vinta
    # una bustina mancante (come prima dell'aggiornamento): il controllo la rida, una sola volta
    Pack.query.filter_by(reason="win").first().__class__.query.filter_by(reason="win").delete()
    db.session.commit()
    assert sum(stickers.grant_missing_win_packs().values()) == 2
    assert win("mario@test.it") == 1 and win("luigi@test.it") == 1
    assert stickers.grant_missing_win_packs() == {}  # di nuovo a posto: niente doppioni
    # referto corretto: la scommessa persa diventa vinta, la bustina arriva col ricalcolo
    res = client.post(f"/api/admin/matches/{mid}/resettle", headers=admin, json={"overrides": {str(b.id): "won"}})
    assert res.status_code == 200
    assert Bet.query.filter_by(option_id=b.id).first().status == "won"
    assert win("mario@test.it") == 2


def test_manual_bet_can_be_added_while_open_and_decided_true_or_false(client, admin, seeded):
    from app.models import BetOption
    mid = _open(client, admin)  # pubblicata e aperta
    mario = register(client, "mario@test.it", "Mario")
    add = lambda label, odds: client.post(f"/api/admin/matches/{mid}/options", headers=admin, json={"label": label, "odds": odds})
    assert add("Il coach chiama 2 time-out nel 1° set", 3.5).status_code == 201  # a partita aperta
    assert add("x", 0.5).status_code == 400 and add("", 2).status_code == 400
    opt = BetOption.query.filter_by(match_id=mid, template="custom", label="Il coach chiama 2 time-out nel 1° set").first()
    assert client.get(f"/api/matches/{mid}", headers=mario).status_code == 200
    assert client.post("/api/bets", headers=mario, json={"option_id": opt.id, "stake": 100}).status_code == 201
    # decisa a mano a fine partita: vera = vinta con la quota scelta
    before = client.get("/api/me", headers=mario).json["user"]["balance"]
    _settle(client, admin, mid, force={str(opt.id): "won"})
    assert client.get("/api/me", headers=mario).json["user"]["balance"] >= before + 350
    # a partita iniziata non si aggiunge più
    mid2 = _open(client, admin)
    from app.models import Match, utcnow
    from datetime import timedelta
    db.session.get(Match, mid2).starts_at = utcnow() - timedelta(minutes=1)
    db.session.commit()
    assert client.post(f"/api/admin/matches/{mid2}/options", headers=admin, json={"label": "tardi", "odds": 2}).status_code == 400


def test_currency_name_and_coin(client, admin, seeded):
    """L'admin sceglie il nome dei punti e l'immagine della moneta; il resto dell'app lo legge dalle regole."""
    import base64, io
    from PIL import Image
    assert client.get("/api/rules", headers=admin).json["currency"] == {"name": "pt", "coin_url": None}
    assert client.put("/api/admin/currency", json={"name": "Bullini"}, headers=admin).status_code == 200
    buf = io.BytesIO()
    Image.new("RGB", (60, 40), "#3366cc").save(buf, "PNG")
    data = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    r = client.post("/api/admin/currency/image", json={"image": data}, headers=admin).json["currency"]
    assert r["name"] == "Bullini" and r["coin_url"].startswith("/media/coin/")
    assert client.get("/api/rules", headers=admin).json["currency"]["name"] == "Bullini"
    mario = register(client, "mario@test.it", "Mario")
    assert client.put("/api/admin/currency", json={"name": "x"}, headers=mario).status_code in (401, 403)
    client.put("/api/admin/currency", json={"name": ""}, headers=admin)
    client.delete("/api/admin/currency/image", headers=admin)
    assert client.get("/api/rules", headers=admin).json["currency"] == {"name": "pt", "coin_url": None}
