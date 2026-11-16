"""Figurine: avatar dalla foto, bustina del giorno, apertura, bustine per le giocate vinte, obiettivi."""
import base64
import io

from PIL import Image
from conftest import register
from datetime import timedelta

from test_extras import _open, _opts, _settle

from app.models import utcnow

from app import publicid, stickers
from app.models import Pack, Player, UserSticker, db


def _photo(color=(180, 120, 90)):
    img = Image.new("RGB", (300, 400), color)
    for x in range(100, 200):  # un "viso" più chiaro, per avere contorni
        for y in range(80, 200):
            img.putpixel((x, y), (230, 190, 160))
    buf = io.BytesIO()
    img.save(buf, "JPEG")
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def test_avatar_from_photo_and_grey_without(client, admin, seeded):
    p = Player.query.filter(Player.role != "A").first()
    assert client.get("/api/stickers", headers=admin).json["players"][0]["avatar_url"] is None
    res = client.post(f"/api/admin/players/{p.id}/photo", headers=admin, json={"image": _photo()})
    assert res.status_code == 200, res.json
    url = res.json["player"]["avatar_url"]
    assert url.startswith("/media/avatars/")
    img = client.get(url)
    assert img.status_code == 200 and img.mimetype == "image/png"
    # avatar già pronto, foto non valida, foto tolta
    assert client.post(f"/api/admin/players/{p.id}/photo", headers=admin, json={"image": _photo(), "ready": True}).status_code == 200
    assert client.post(f"/api/admin/players/{p.id}/photo", headers=admin, json={"image": "data:image/png;base64,xxx"}).status_code == 400
    assert client.delete(f"/api/admin/players/{p.id}/photo", headers=admin).json["player"]["avatar_url"] is None
    mario = register(client, "mario@test.it", "Mario")
    assert client.post(f"/api/admin/players/{p.id}/photo", headers=mario, json={"image": _photo()}).status_code == 403
    assert client.get("/media/photos/qualcosa.png").status_code == 404  # le foto originali non si servono


def test_ready_avatar_kept_as_is(client, admin, seeded):
    p = Player.query.filter(Player.role != "A").first()
    res = client.post(f"/api/admin/players/{p.id}/photo", headers=admin, json={"image": _photo(), "ready": True})
    assert res.status_code == 200
    img = Image.open(io.BytesIO(client.get(res.json["player"]["avatar_url"]).data))
    assert img.size == stickers.AVATAR_SIZE


def test_daily_pack_open_and_rarities(client, admin, seeded):
    mario = register(client, "mario@test.it", "Mario")
    album = client.get("/api/stickers", headers=mario).json
    # la prima volta: benvenuto + bustina del giorno
    assert sorted(p["reason"] for p in album["packs"]) == ["daily", "gift"]
    assert client.get("/api/stickers", headers=mario).json["packs"] == album["packs"]  # niente doppioni
    assert client.get("/api/me", headers=mario).json["user"]["packs"] == 2
    gift = next(p["id"] for p in album["packs"] if p["reason"] == "gift")
    assert client.post(f"/api/stickers/packs/{gift}/open", headers=mario).status_code == 200
    assert client.get("/api/me", headers=mario).json["user"]["packs"] == 1  # il benvenuto non torna
    pid = next(p["id"] for p in album["packs"] if p["reason"] == "daily")
    assert client.post(f"/api/stickers/packs/{pid}/open", headers=admin).status_code == 400  # non è sua
    res = client.post(f"/api/stickers/packs/{pid}/open", headers=mario).json
    assert len(res["cards"]) == stickers.PACK_SIZE
    assert [c["rarity"] for c in res["cards"]] == sorted(c["rarity"] for c in res["cards"])
    assert stickers.PACK_SIZE == 3 and len({c["player_id"] for c in res["cards"]}) == 3  # 3 giocatori diversi
    assert sum(res["album"]["owned"].values()) == 2 * stickers.PACK_SIZE and res["album"]["packs"] == []
    assert client.post(f"/api/stickers/packs/{pid}/open", headers=mario).status_code == 400  # già aperta
    # le rarità calano: su tante estrazioni le comuni sono di più delle rare, e così via
    counts = [0, 0, 0, 0]
    for _ in range(4000):
        counts[stickers.draw_rarity()] += 1
    assert counts[0] > counts[1] > counts[2] > counts[3] > 0
    # la seconda figurina della bustina dà oro e platino più spesso della prima
    first = sum(stickers.draw_rarity(stickers.SLOT_ODDS[0]) >= 2 for _ in range(6000))
    second = sum(stickers.draw_rarity(stickers.SLOT_ODDS[1]) >= 2 for _ in range(6000))
    assert second > 1.5 * first
    assert stickers.SLOT_ODDS == [(60, 30, 9.5, 0.5), (55, 28, 14, 3), (50, 28, 16, 6)]
    ach = {a["key"]: a for a in client.get("/api/achievements", headers=mario).json["achievements"]}
    assert ach["stk_first"]["unlocked"] and not ach["stk_all"]["unlocked"]


def test_extra_pack_for_each_won_bet(client, admin, seeded):
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    a, b, c = _opts(mid, "custom", "team_aces_min", "win")
    client.post("/api/bets", headers=mario, json={"option_id": a.id, "stake": 50})
    client.post("/api/bets", headers=mario, json={"option_id": b.id, "stake": 50})
    client.post("/api/bets", headers=mario, json={"option_id": c.id, "stake": 50})
    _settle(client, admin, mid, force={str(a.id): "won", str(b.id): "won", str(c.id): "lost"})
    wins = Pack.query.filter_by(reason="win").all()
    assert len(wins) == 2 and all(p.user_id == wins[0].user_id for p in wins)
    stickers.grant_for_wins(db.session.get(__import__("app.models", fromlist=["Match"]).Match, mid))
    db.session.commit()
    assert Pack.query.filter_by(reason="win").count() == 2  # mai due volte


def test_green_screen_avatar_is_cut_out(client, admin, seeded):
    from PIL import ImageDraw
    p = Player.query.filter(Player.role != "A").first()
    img = Image.new("RGB", (600, 800), (0, 255, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((220, 120, 380, 300), fill=(220, 180, 150))
    d.rectangle((150, 300, 450, 800), fill=(110, 25, 40))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    data = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    res = client.post(f"/api/admin/players/{p.id}/photo", headers=admin, json={"image": data, "ready": True})
    av = Image.open(io.BytesIO(client.get(res.json["player"]["avatar_url"]).data)).convert("RGBA")
    assert av.getpixel((3, 3))[3] == 0  # sfondo trasparente
    assert av.getpixel((av.width // 2, av.height - 5))[3] == 255  # la maglia resta


def test_absent_player_no_bets_no_scout_but_sticker(client, admin, seeded):
    from app.generator import generate_options
    from app.models import Match
    from test_scout import _live_match
    p = Player.query.filter(Player.role == "O").first()
    assert client.put(f"/api/admin/players/{p.id}", headers=admin, json={"absent": True}).json["player"]["absent"] is True
    # niente scommesse su di lui
    mid = _open(client, admin)
    match = db.session.get(Match, mid)
    generate_options(match, seed=3)
    db.session.commit()
    assert all(o.player_id != p.id for o in match.options)
    # resta nelle figurine e in Squadra (con lo stato)
    assert p.id in [x["id"] for x in client.get("/api/stickers", headers=admin).json["players"]]
    team = {x["id"]: x for x in client.get("/api/players", headers=admin).json["players"]}
    assert team[p.id]["absent"] is True
    # non compare nello scout
    live = _live_match(client, admin)
    assert p.id not in [x["id"] for x in client.get(f"/api/scout/matches/{live}", headers=admin).json["players"]]
    # rientrato: torna tutto
    client.put(f"/api/admin/players/{p.id}", headers=admin, json={"absent": False})
    assert p.id in [x["id"] for x in client.get(f"/api/scout/matches/{live}", headers=admin).json["players"]]


def test_exchange_ten_duplicates_for_a_missing_one(client, admin, seeded):
    mario = register(client, "mario@test.it", "Mario")
    uid = __import__("app.models", fromlist=["User"]).User.query.filter_by(email="mario@test.it").one().id
    players = stickers.collectable_players()
    a, b = players[0], players[1]
    # 7 copie di a e 5 di b in bronzo: 6 + 4 = 10 doppioni
    db.session.add_all([UserSticker(user_id=uid, player_id=a.id, rarity=0, count=7),
                        UserSticker(user_id=uid, player_id=b.id, rarity=0, count=5)])
    db.session.commit()
    album = client.get("/api/stickers", headers=mario).json
    bronze = album["exchange"][0]
    assert bronze["dupes"] == 10 and bronze["missing"] == len(players) - 2
    assert client.post("/api/stickers/exchange", headers=mario, json={"rarity": 1}).status_code == 400  # niente argenti doppi
    res = client.post("/api/stickers/exchange", headers=mario, json={"rarity": 0})
    assert res.status_code == 200, res.json
    got = res.json["card"]
    assert got["rarity"] == 0 and got["player_id"] not in (a.id, b.id)
    owned = res.json["album"]["owned"]
    assert owned[f"{a.id}:0"] >= 1 and owned[f"{b.id}:0"] >= 1 and owned[f"{got['player_id']}:0"] == 1
    assert res.json["album"]["exchange"][0]["dupes"] == 0
    assert client.post("/api/stickers/exchange", headers=mario, json={"rarity": 0}).status_code == 400  # finiti
    ach = {x["key"]: x for x in client.get("/api/achievements", headers=mario).json["achievements"]}
    assert ach["stk_swap"]["unlocked"] and not ach["stk_first"]["unlocked"]  # lo scambio non è una bustina


def test_trades_between_teammates_same_rarity(client, admin, seeded):
    from app.models import Trade, User
    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")
    uid = lambda e: User.query.filter_by(email=e).one().id
    m, l = uid("mario@test.it"), uid("luigi@test.it")
    players = stickers.collectable_players()
    a, b, c = players[0], players[1], players[2]
    db.session.add_all([UserSticker(user_id=m, player_id=a.id, rarity=1, count=3),   # Mario: argento di a doppio
                        UserSticker(user_id=l, player_id=b.id, rarity=1, count=2),   # Luigi: argento di b doppio
                        UserSticker(user_id=l, player_id=c.id, rarity=1, count=1)])  # c: copia unica, non si scambia
    db.session.commit()
    market = client.get("/api/stickers/trades?rarity=1", headers=mario).json["market"]
    assert market["my_dupes"] == [a.id]
    luigi_offer = next(o for o in market["others"] if o["user_id"] == publicid.of(l))
    assert luigi_offer["dupes"] == [b.id] and luigi_offer["useful"] == [b.id]
    post = lambda h, **kw: client.post("/api/stickers/trades", headers=h, json={"to_user_id": publicid.of(l), "rarity": 1, "give": a.id, "want": b.id, **kw})
    assert post(mario, want=c.id).status_code == 400   # c non è un doppione di Luigi
    assert post(mario, rarity=0).status_code == 400     # rarità diversa: niente
    assert post(luigi).status_code == 400               # Luigi non ha il doppione di a
    res = post(mario)
    assert res.status_code == 201, res.json
    assert post(mario).status_code == 400  # stessa proposta due volte
    tid = res.json["trades"]["outgoing"][0]["id"]
    assert client.get("/api/me", headers=luigi).json["user"]["trades"] == 1
    assert client.post(f"/api/stickers/trades/{tid}/accept", headers=mario).status_code == 400  # non è sua da accettare
    res = client.post(f"/api/stickers/trades/{tid}/accept", headers=luigi)
    assert res.status_code == 200 and res.json["status"] == "accepted"
    count = lambda u, p: UserSticker.query.filter_by(user_id=u, player_id=p, rarity=1).first().count
    assert (count(m, a.id), count(m, b.id), count(l, b.id), count(l, a.id)) == (2, 1, 1, 1)
    assert client.post(f"/api/stickers/trades/{tid}/decline", headers=luigi).status_code == 400  # già chiuso
    # rifiuto e ritiro
    t2 = client.post("/api/stickers/trades", headers=mario, json={"to_user_id": publicid.of(l), "rarity": 1, "give": a.id, "want": b.id})
    assert t2.status_code == 400  # Luigi ora ha una sola copia di b
    UserSticker.query.filter_by(user_id=l, player_id=b.id, rarity=1).first().count = 2
    db.session.commit()
    t2 = post(mario).json["trades"]["outgoing"][0]["id"]
    assert client.post(f"/api/stickers/trades/{t2}/decline", headers=luigi).json["status"] == "declined"
    t3 = post(mario).json["trades"]["outgoing"][0]["id"]
    assert client.post(f"/api/stickers/trades/{t3}/cancel", headers=luigi).status_code == 400  # ritira solo chi propone
    assert client.post(f"/api/stickers/trades/{t3}/cancel", headers=mario).json["status"] == "cancelled"
    # proposta che decade: il doppione nel frattempo non c'è più
    t4 = post(mario).json["trades"]["outgoing"][0]["id"]
    UserSticker.query.filter_by(user_id=m, player_id=a.id, rarity=1).first().count = 1
    db.session.commit()
    assert client.post(f"/api/stickers/trades/{t4}/accept", headers=luigi).status_code == 400
    assert db.session.get(Trade, t4).status == "cancelled"


def test_admin_gifts_packs_and_public_profile(client, admin, seeded):
    from app.models import User
    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")
    m = User.query.filter_by(email="mario@test.it").one().id
    res = client.post("/api/admin/stickers/gift", headers=admin, json={"user_ids": [m], "count": 3, "note": "Derby vinto"})
    assert res.status_code == 200 and res.json["packs"] == 3
    gifts = Pack.query.filter_by(user_id=m, reason="gift", note="Derby vinto").count()
    assert gifts == 3
    assert client.post("/api/admin/stickers/gift", headers=mario, json={"all": True}).status_code == 403
    # un altro admin (nominato dall'app) non regala bustine: solo il proprietario (ADMIN_EMAILS)
    luigi = register(client, "vice@test.it", "Vice")
    lid = next(u["id"] for u in client.get("/api/admin/users", headers=admin).json["users"] if u["email"] == "vice@test.it")
    client.post(f"/api/admin/users/{lid}/admin", headers=admin, json={"is_admin": True})
    assert client.get("/api/me", headers=luigi).json["user"]["is_superadmin"] is False
    assert client.post("/api/admin/stickers/gift", headers=luigi, json={"all": True}).status_code == 403
    assert client.post("/api/admin/stickers/gift", headers=admin, json={"count": 2}).status_code == 400  # a chi?
    assert client.post("/api/admin/stickers/gift", headers=admin, json={"user_ids": [m], "count": 50}).status_code == 400
    everyone = client.post("/api/admin/stickers/gift", headers=admin, json={"all": True, "count": 1}).json
    assert everyone["users"] == User.query.count()
    # profilo pubblico: album e obiettivi, niente email
    pack = Pack.query.filter_by(user_id=m, opened_at=None).first()
    client.post(f"/api/stickers/packs/{pack.id}/open", headers=mario)
    prof = client.get(f"/api/users/{publicid.of(m)}/profile", headers=luigi).json
    assert prof["user"] == {"id": publicid.of(m), "name": "Mario"} and prof["is_me"] is False
    assert prof["album"]["distinct"] == 3 and "email" not in str(prof)
    assert any(a["name"] == "Collezionista" for a in prof["achievements"])


def test_sticker_boosts_odds_on_that_player(client, admin, seeded):
    from app.models import BetOption, User
    from test_extras import _open
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    m = User.query.filter_by(email="mario@test.it").one().id
    p = Player.query.filter(Player.role != "A").first()
    opt = BetOption(match_id=mid, template="player_points_min", player_id=p.id, threshold=3, label="prova punti", odds=2.0)
    other = BetOption(match_id=mid, template="custom", label="senza giocatore", odds=2.0)
    db.session.add_all([opt, other, UserSticker(user_id=m, player_id=p.id, rarity=0, count=1),
                        UserSticker(user_id=m, player_id=p.id, rarity=2, count=1)])
    db.session.commit()
    detail = {o["id"]: o for o in client.get(f"/api/matches/{mid}", headers=mario).json["options"]}
    assert detail[opt.id]["boost"] == {"rarity": 2, "pct": 15, "odds": 2.3, "special": False}  # conta la più rara: oro
    assert "boost" not in detail[other.id]
    assert "boost" not in {o["id"]: o for o in client.get(f"/api/matches/{mid}", headers=admin).json["options"]}[opt.id]
    bet = client.post("/api/bets", headers=mario, json={"option_id": opt.id, "stake": 100}).json["bet"]
    assert bet["odds"] == 2.3 and bet["boost"] == 2 and bet["potential_win"] == 230
    plain = client.post("/api/bets", headers=mario, json={"option_id": other.id, "stake": 100}).json["bet"]
    assert plain["odds"] == 2.0 and plain["boost"] is None
    # cambiando la puntata il bonus resta
    assert client.put(f"/api/bets/{bet['id']}", headers=mario, json={"stake": 50}).json["bet"]["odds"] == 2.3


def test_limited_expansion_daily_special_pack(client, admin, seeded):
    import datetime as dt
    from app.models import Expansion, User
    mario = register(client, "mario@test.it", "Mario")
    players = [p.id for p in stickers.collectable_players()[:5]]
    today = stickers._today()
    body = {"name": "Natale 2026", "theme": "natale", "starts_on": (today - dt.timedelta(days=1)).isoformat(),
            "ends_on": (today + dt.timedelta(days=20)).isoformat(), "player_ids": players,
            "titles": {str(players[0]): "Babbo Rossi"}}
    assert client.post("/api/admin/expansions", headers=mario, json=body).status_code == 403
    assert client.post("/api/admin/expansions", headers=admin, json={**body, "ends_on": "2020-01-01"}).status_code == 400
    res = client.post("/api/admin/expansions", headers=admin, json=body)
    assert res.status_code == 201, res.json
    exp = res.json["expansion"]
    assert len(exp["cards"]) == 5 and exp["status"] == "in_corso" and exp["cards"][0]["title"] == "Babbo Rossi"
    # immagine speciale di una carta
    card = exp["cards"][0]
    up = client.put(f"/api/admin/expansions/{exp['id']}/cards/{card['id']}", headers=admin, json={"image": _photo()})
    assert up.json["expansion"]["cards"][0]["image_url"].startswith("/media/avatars/exp-")
    # una bustina speciale al giorno, in più a quelle normali
    album = client.get("/api/stickers", headers=mario).json
    special = [p for p in album["packs"] if p["reason"] == "exp"]
    assert len(special) == 1 and special[0]["expansion_id"] == exp["id"]
    assert len([p for p in client.get("/api/stickers", headers=mario).json["packs"] if p["reason"] == "exp"]) == 1
    opened = client.post(f"/api/stickers/packs/{special[0]['id']}/open", headers=mario).json
    assert len(opened["cards"]) == 1 and opened["cards"][0]["special"]["theme"] == "natale"
    e = next(x for x in opened["album"]["expansions"] if x["id"] == exp["id"])
    assert sum(c["count"] for c in e["cards"]) == 1
    # trovata da qualcuno: non si cancella, si sospende
    assert client.delete(f"/api/admin/expansions/{exp['id']}", headers=admin).status_code == 400
    client.put(f"/api/admin/expansions/{exp['id']}", headers=admin, json={"active": False})
    assert stickers.active_expansions() == []
    # fuori dal periodo niente bustine speciali
    db.session.get(Expansion, exp["id"]).active = True
    db.session.get(Expansion, exp["id"]).ends_on = today - dt.timedelta(days=1)
    db.session.commit()
    luigi = register(client, "luigi@test.it", "Luigi")
    assert not [p for p in client.get("/api/stickers", headers=luigi).json["packs"] if p["reason"] == "exp"]


def test_expansion_settings_configurable(client, admin, seeded):
    import datetime as dt
    mario = register(client, "mario@test.it", "Mario")
    players = [p.id for p in stickers.collectable_players()[:4]]
    today = stickers._today()
    body = {"name": "TOTS", "theme": "tots", "starts_on": today.isoformat(), "ends_on": (today + dt.timedelta(days=5)).isoformat(),
            "player_ids": players[:3], "packs_per_day": 2, "cards_per_pack": 2}
    exp = client.post("/api/admin/expansions", headers=admin, json=body).json["expansion"]
    assert exp["packs_per_day"] == 2 and exp["cards_per_pack"] == 2
    assert client.post("/api/admin/expansions", headers=admin, json={**body, "cards_per_pack": 0}).status_code == 400
    # una carta in più dopo la creazione
    exp = client.post(f"/api/admin/expansions/{exp['id']}/cards", headers=admin, json={"player_id": players[3], "title": "MVP"}).json["expansion"]
    assert len(exp["cards"]) == 4
    packs = [p for p in client.get("/api/stickers", headers=mario).json["packs"] if p["reason"] == "exp"]
    assert len(packs) == 2
    opened = client.post(f"/api/stickers/packs/{packs[0]['id']}/open", headers=mario).json
    ids = [c["special"]["card_id"] for c in opened["cards"]]
    assert len(ids) == 2 and len(set(ids)) == 2
    # una carta trovata non si toglie, una non trovata sì
    assert client.delete(f"/api/admin/expansions/{exp['id']}/cards/{ids[0]}", headers=admin).status_code == 400
    free = next(c["id"] for c in exp["cards"] if c["id"] not in ids)
    assert len(client.delete(f"/api/admin/expansions/{exp['id']}/cards/{free}", headers=admin).json["expansion"]["cards"]) == 3
    # più bustine al giorno anche a metà giornata
    client.put(f"/api/admin/expansions/{exp['id']}", headers=admin, json={"packs_per_day": 3})
    assert len([p for p in client.get("/api/stickers", headers=mario).json["packs"] if p["reason"] == "exp"]) == 2


def _totw_match(client, admin, stars):
    """Partita chiusa col referto: stars = {player_id: punti}."""
    from test_extras import SETS_3_1, _open
    from app.models import Match
    mid = _open(client, admin)
    db.session.get(Match, mid).starts_at = utcnow() - timedelta(minutes=5)
    db.session.commit()
    rows = [{"player_id": pid, "played": True, "points": pts, "sets_played": 4} for pid, pts in stars.items()]
    client.put(f"/api/admin/matches/{mid}/result", headers=admin,
               json={"sets_won": 3, "sets_lost": 1, "stats": rows, "set_scores": SETS_3_1, "subs": 0, "timeouts": 0})
    detail = client.get(f"/api/admin/matches/{mid}", headers=admin).json
    overrides = {k: "lost" for k, v in detail["preview"].items() if v == "pending"}
    assert client.post(f"/api/admin/matches/{mid}/settle", headers=admin, json={"overrides": overrides}).status_code == 200
    return mid


def test_team_of_the_week(client, admin, seeded):
    from app.models import Expansion, Match
    mario = register(client, "mario@test.it", "Mario")
    ps = [p for p in stickers.collectable_players() if p.role != "A"]
    a, b, c = ps[0].id, ps[1].id, ps[2].id
    mid = _totw_match(client, admin, {a: 15, b: 9, c: 4})
    # a giornata chiusa: bozza con i 2 migliori, da confermare, non ancora nelle bustine
    data = client.get("/api/admin/expansions", headers=admin).json
    totw = next(e for e in data["expansions"] if e["kind"] == "totw")
    assert totw["status"] == "da_confermare" and [x["player_id"] for x in totw["cards"]] == [a, b]
    assert "15 punti" in totw["cards"][0]["why"] and totw["drop_pct"] == 30
    # gli errori nel motivo sono solo quelli veri: le murate prese non si contano
    from app.models import PlayerStat
    st = PlayerStat.query.filter_by(match_id=totw["match_id"], player_id=a).first()
    st.attack_errors, st.serve_errors, st.other_errors, st.blocked = 1, 2, 0, 5
    db.session.commit()
    assert stickers.rating_why(st).endswith("3 errori")
    assert stickers.drop_pool() == []
    assert client.get("/api/stickers", headers=mario).json["totw"] is None
    # l'admin cambia un giocatore e conferma
    client.delete(f"/api/admin/expansions/{totw['id']}/cards/{totw['cards'][1]['id']}", headers=admin)
    client.post(f"/api/admin/expansions/{totw['id']}/cards", headers=admin, json={"player_id": c})
    pub = client.post(f"/api/admin/expansions/{totw['id']}/publish", headers=admin).json["expansion"]
    assert pub["status"] == "in_corso" and all(x["nth"] == 1 for x in pub["cards"])
    # nelle bustine normali, in più (qui sempre, con il 100%)
    client.put(f"/api/admin/expansions/{totw['id']}", headers=admin, json={"drop_pct": 100})
    pack = client.get("/api/stickers", headers=mario).json["packs"][0]
    cards = client.post(f"/api/stickers/packs/{pack['id']}/open", headers=mario).json["cards"]
    assert len(cards) == 4 and cards[-1]["special"]["theme"] == "totw"
    # una carta speciale vale come un oro sulle quote (se non ha di meglio)
    uid = next(u["id"] for u in client.get("/api/admin/users", headers=admin).json["users"] if u["email"] == "mario@test.it")
    level = stickers.boost_levels(uid)[cards[-1]["player_id"]]
    assert level[2] is True and level[1] >= 10  # carta speciale: almeno bronzo + 5%
    # la partita dopo inizia: non si trova più; l'admin lo può forzare
    nxt = _open(client, admin)
    assert stickers.totw_open(db.session.get(Expansion, totw["id"]))
    db.session.get(Match, nxt).starts_at = utcnow() - timedelta(minutes=1)
    db.session.commit()
    assert not stickers.totw_open(db.session.get(Expansion, totw["id"]))
    client.put(f"/api/admin/expansions/{totw['id']}", headers=admin, json={"force": "open"})
    assert stickers.totw_open(db.session.get(Expansion, totw["id"]))
    client.put(f"/api/admin/expansions/{totw['id']}", headers=admin, json={"force": None})
    # chi c'era già: alla seconda volta la carta porta il 2
    db.session.get(Match, nxt).status = "locked"
    db.session.commit()
    mid2 = _totw_match(client, admin, {a: 20, c: 12, b: 1})
    second = client.post("/api/admin/totw", headers=admin, json={"match_id": mid2}).json["expansion"]
    second = client.post(f"/api/admin/expansions/{second['id']}/publish", headers=admin).json["expansion"]
    assert sorted(x["nth"] for x in second["cards"]) == [2, 2]
    # un solo raccoglitore con le carte di tutte le settimane: quelle trovate e quelle che si trovano ora
    client.put(f"/api/admin/expansions/{second['id']}", headers=admin, json={"force": "open"})
    binder = client.get("/api/stickers", headers=mario).json["totw"]
    assert not [e for e in client.get("/api/stickers", headers=mario).json["expansions"] if e["kind"] == "totw"]
    week2 = [c for c in binder["cards"] if c["expansion_id"] == second["id"]]
    assert len(week2) == 2 and all(c["open"] and c["nth"] == 2 and c["match"].startswith("vs ") for c in week2)
    assert any(c["expansion_id"] == totw["id"] and c["count"] for c in binder["cards"])  # la prima settimana resta


def test_coach_sticker_boosts_every_bet_on_the_coach(client, admin, seeded):
    """Le scommesse su cambi e timeout del coach sono "di squadra" (senza giocatore), ma la figurina
    dell'allenatore le maggiora tutte, come il suo cartellino."""
    from app.models import BetOption, User
    from test_extras import _open
    coach = Player(name="Marcello", role="A", usage="rotazione")
    db.session.add(coach)
    db.session.commit()
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    m = User.query.filter_by(email="mario@test.it").one().id
    opts = [BetOption(match_id=mid, template="coach_subs_min", threshold=4, label="coach cambi", odds=2.0),
            BetOption(match_id=mid, template="coach_timeouts_max", threshold=2, label="coach timeout", odds=2.0),
            BetOption(match_id=mid, template="yellow_card", player_id=coach.id, label="coach giallo", odds=2.0),
            BetOption(match_id=mid, template="win", label="vinciamo", odds=2.0)]
    db.session.add_all(opts + [UserSticker(user_id=m, player_id=coach.id, rarity=1, count=1)])
    db.session.commit()
    detail = {o["id"]: o for o in client.get(f"/api/matches/{mid}", headers=mario).json["options"]}
    assert [detail[o.id].get("boost", {}).get("odds") for o in opts] == [2.2, 2.2, 2.2, None]


def test_diamond_jersey(client, admin, seeded, monkeypatch):
    """Maglia diamante: esce solo se l'admin ha caricato la foto, compare nell'album e sblocca l'obiettivo."""
    from app.models import Pack, User
    mario = register(client, "mario@test.it", "Mario")
    m = User.query.filter_by(email="mario@test.it").one().id
    assert client.get("/api/stickers", headers=mario).json["jerseys"] == []
    assert client.post("/api/admin/jerseys/home", headers=mario, json={"image": _photo()}).status_code == 403
    assert client.post("/api/admin/jerseys/terza", headers=admin, json={"image": _photo()}).status_code == 400
    res = client.post("/api/admin/jerseys/home", headers=admin, json={"image": _photo()})
    assert res.status_code == 200 and res.json["jerseys"]["home"]["image_url"].startswith("/media/jerseys/home-")
    assert client.get(res.json["jerseys"]["home"]["image_url"]).status_code == 200
    album = client.get("/api/stickers", headers=mario).json["jerseys"]
    assert [(j["jersey"], j["count"]) for j in album] == [("home", 0)]  # la trasferta non c'è: non si trova
    monkeypatch.setattr(stickers, "JERSEY_DROP_PCT", 100)  # bustina fortunata
    pack = Pack(user_id=m, reason="gift", note="prova")
    db.session.add(pack)
    db.session.commit()
    cards = client.post(f"/api/stickers/packs/{pack.id}/open", headers=mario).json["cards"]
    jersey = [c for c in cards if c.get("jersey")]
    assert len(jersey) == 1 and jersey[0]["jersey"] == "home" and jersey[0]["new"] is True
    assert client.get("/api/stickers", headers=mario).json["jerseys"][0]["count"] == 1
    ach = {a["key"]: a for a in client.get("/api/achievements", headers=mario).json["achievements"]}
    assert ach["stk_diamond"]["unlocked"] is True and ach["stk_diamond"]["tier"] == "legendary"


def test_easter_eggs(client, monkeypatch):
    from datetime import datetime
    from app import eggs
    mario = register(client, "mario@test.it", "Mario")
    assert client.post("/api/eggs", headers=mario, json={"key": "inventato"}).status_code == 400
    assert client.post("/api/eggs", headers=mario, json={"key": "crest"}).json == {"new": True, "found": 1, "total": 3}
    assert client.post("/api/eggs", headers=mario, json={"key": "crest"}).json["new"] is False
    client.post("/api/eggs", headers=mario, json={"key": "ball"})

    class Notte(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 12, 15, 0, tzinfo=tz)
    monkeypatch.setattr(eggs, "datetime", Notte)
    assert client.post("/api/eggs", headers=mario, json={"key": "night"}).status_code == 400  # di giorno no

    class Notte3(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 12, 3, 20, tzinfo=tz)
    monkeypatch.setattr(eggs, "datetime", Notte3)
    assert client.post("/api/eggs", headers=mario, json={"key": "night"}).json["found"] == 3
    ach = {a["key"]: a["unlocked"] for a in client.get("/api/achievements", headers=mario).json["achievements"]}
    assert ach["egg_1"] and ach["egg_all"]


def test_jersey_green_background_removed(client, admin, seeded):
    img = Image.new("RGB", (400, 400), (0, 177, 64))  # green screen
    for x in range(120, 280):  # la "maglia" al centro, rossa
        for y in range(80, 330):
            img.putpixel((x, y), (190, 20, 40))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    data = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    url = client.post("/api/admin/jerseys/home", headers=admin, json={"image": data}).json["jerseys"]["home"]["image_url"]
    saved = Image.open(io.BytesIO(client.get(url).data)).convert("RGBA")
    assert saved.size == (720, 960)
    assert saved.getpixel((5, 5))[3] == 0  # angolo: sfondo tolto
    r, g, b, a = saved.getpixel((360, 480))  # centro: la maglia resta
    assert a == 255 and r > 150 and g < 60


def test_special_card_adds_five_points_and_open_bets_follow_new_stickers(client, admin, seeded):
    """Carta speciale = bonus della figurina normale più rara + 5%. Una figurina trovata dopo la giocata alza la quota
    di singole e multiple ancora aperte, con una notifica. Una quota giocata da sola non va anche in multipla."""
    from datetime import date, timedelta

    from conftest import register
    from test_extras import _open

    from app import push, stickers
    from app.models import (Bet, BetOption, Expansion, ExpansionCard, Multiple, Player, User, UserExpansionCard, UserSticker, db)
    mario = register(client, "mario@test.it", "Mario")
    mid = _open(client, admin)
    me = User.query.filter_by(name="Mario").one()
    opts = BetOption.query.filter(BetOption.match_id == mid, BetOption.player_id.isnot(None)).all()
    a = opts[0]
    b = next(o for o in opts if o.player_id != a.player_id)
    c = next(o for o in opts if o.player_id not in (a.player_id, b.player_id))

    # nessuna figurina: quota normale; poi giocata singola su a e multipla con b e c
    res = client.post("/api/bets", headers=mario, json={"option_id": a.id, "stake": 100})
    assert res.status_code == 201 and res.json["bet"]["odds"] == a.odds
    # già giocata da sola: non può stare in una multipla (e nemmeno al contrario)
    assert client.post("/api/multiples", headers=mario, json={"option_ids": [a.id, b.id], "stake": 50}).status_code == 400
    res = client.post("/api/multiples", headers=mario, json={"option_ids": [b.id, c.id], "stake": 50})
    assert res.status_code == 201, res.json
    mult_before = res.json["multiple"]["odds"]
    assert client.post("/api/bets", headers=mario, json={"option_id": b.id, "stake": 50}).status_code == 400

    # trovo la figurina oro di a e la bronzo di b: le quote aperte salgono, una notifica per l'utente
    sent = []
    import app.push as pushmod
    orig = pushmod.send
    pushmod.send = lambda ids, title, body, url="/": sent.append((ids, title, body)) or 0
    try:
        db.session.add(UserSticker(user_id=me.id, player_id=a.player_id, rarity=2, count=1))
        db.session.add(UserSticker(user_id=me.id, player_id=b.player_id, rarity=0, count=1))
        db.session.commit()
        assert stickers.refresh_bets(me.id) == 2
    finally:
        pushmod.send = orig
    assert Bet.query.filter_by(user_id=me.id).one().odds == round(a.odds * 1.15, 2)
    assert Multiple.query.filter_by(user_id=me.id).one().odds > mult_before
    assert sent and "figurina" in sent[0][1] and sent[0][0] == [me.id]
    assert stickers.refresh_bets(me.id) == 0  # niente di nuovo: niente notifiche in più

    # carta speciale: +5% sopra la figurina normale più rara (oro 15% → 20%); senza figurine normali vale come un bronzo (5+5)
    exp = Expansion(name="Prova", theme="speciale", starts_on=date.today() - timedelta(days=1),
                    ends_on=date.today() + timedelta(days=1), packs_per_day=1, cards_per_pack=1, kind="limited")
    db.session.add(exp)
    db.session.flush()
    for pid in (a.player_id, c.player_id):
        card = ExpansionCard(expansion_id=exp.id, player_id=pid)
        db.session.add(card)
        db.session.flush()
        db.session.add(UserExpansionCard(user_id=me.id, card_id=card.id, count=1))
    db.session.commit()
    levels = stickers.boost_levels(me.id)
    assert levels[a.player_id][1] == 20 and levels[a.player_id][2] is True
    assert levels[c.player_id][1] == 10
    assert levels[b.player_id][1] == 5  # solo bronzo normale


def test_admin_configures_pack_contents(client, admin, seeded):
    """L'admin sceglie quante carte ha la bustina e con che probabilità esce ogni rarità, carta per carta."""
    from conftest import register
    mario = register(client, "mario@test.it", "Mario")
    base = client.get("/api/admin/pack-config", headers=admin).json
    assert base["cards"] == 3 and len(base["odds"]) == 3 and base["max_cards"] == 6
    # solo l'admin; ogni carta deve fare 100
    assert client.put("/api/admin/pack-config", headers=mario, json={"cards": 1, "odds": [[25, 25, 25, 25]]}).status_code == 403
    bad = client.put("/api/admin/pack-config", headers=admin, json={"cards": 2, "odds": [[50, 30, 10, 5], [100, 0, 0, 0]]})
    assert bad.status_code == 400 and "fare 100" in bad.json["error"]
    assert client.put("/api/admin/pack-config", headers=admin, json={"cards": 2, "odds": [[100, 0, 0, 0]]}).status_code == 400
    assert client.put("/api/admin/pack-config", headers=admin, json={"cards": 9, "odds": [[100, 0, 0, 0]] * 9}).status_code == 400
    ok = client.put("/api/admin/pack-config", headers=admin, json={"cards": 4, "odds": [[0, 0, 0, 100]] * 4})
    assert ok.status_code == 200 and ok.json["cards"] == 4
    album = client.get("/api/stickers", headers=mario).json
    assert album["pack_size"] == 4 and album["slot_odds"] == [[0, 0, 0, 100]] * 4
    assert album["rarities"][3]["chance"] == 100  # le probabilità mostrate sono quelle vere
    pid = next(p["id"] for p in album["packs"])
    cards = client.post(f"/api/stickers/packs/{pid}/open", headers=mario).json["cards"]
    assert len([c for c in cards if "slot" in c]) == 4 and all(c["rarity"] == 3 for c in cards if "slot" in c)
    # valori di base
    back = client.put("/api/admin/pack-config", headers=admin, json={"reset": True}).json
    assert back["cards"] == 3 and back["odds"] == base["odds"]


def test_wishes_show_up_in_trades(client, admin, seeded):
    """Il cuore sulle figurine che cerchi: i compagni lo vedono negli scambi e sanno cosa ti serve."""
    from conftest import register

    from app.models import User, UserSticker, db
    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")
    me = User.query.filter_by(name="Mario").one()
    lu = User.query.filter_by(name="Luigi").one()
    pid = client.get("/api/stickers", headers=mario).json["players"][0]["id"]
    # Mario ha due bronzo di quel giocatore (un doppione); Luigi non ce l'ha e lo cerca
    db.session.add(UserSticker(user_id=me.id, player_id=pid, rarity=0, count=2))
    db.session.commit()
    res = client.post("/api/stickers/wishes", headers=luigi, json={"player_id": pid, "rarity": 0})
    assert res.json["on"] is True and res.json["wishes"] == [{"player_id": pid, "rarity": 0}]
    market = client.get("/api/stickers/trades?rarity=0", headers=mario).json["market"]
    row = next(o for o in market["others"] if o["name"] == "Luigi")
    assert row["wants"] == [pid] and row["wants_from_me"] == [pid] and market["wanted_by"][str(pid)] == ["Luigi"]
    assert row["wishes_all"] == [{"player_id": pid, "rarity": 0}]  # tutta la sua lista, di ogni rarità
    # chi ha già la figurina non la cerca; il cuore si toglie con un secondo tocco; c'è un tetto
    assert client.post("/api/stickers/wishes", headers=mario, json={"player_id": pid, "rarity": 0}).status_code == 400
    assert client.post("/api/stickers/wishes", headers=luigi, json={"player_id": pid, "rarity": 0}).json["on"] is False
    assert client.post("/api/stickers/wishes", headers=luigi, json={"player_id": 99999, "rarity": 0}).status_code == 400
    assert client.post("/api/stickers/wishes", headers=luigi, json={"player_id": pid, "rarity": 9}).status_code == 400
    assert lu.id and client.get("/api/stickers", headers=luigi).json["wishes"] == []

def test_admin_sets_the_diamond_jersey_chance(client, admin, seeded):
    from conftest import register
    mario = register(client, "mario@test.it", "Mario")
    cfg = client.get("/api/admin/pack-config", headers=admin).json
    assert cfg["jersey_pct"] == round(100 / 150, 2) or abs(cfg["jersey_pct"] - 100 / 150) < 0.001
    body = {"cards": cfg["cards"], "odds": cfg["odds"]}
    assert client.put("/api/admin/pack-config", headers=mario, json={**body, "jersey_pct": 5}).status_code == 403
    assert client.put("/api/admin/pack-config", headers=admin, json={**body, "jersey_pct": 99}).status_code == 400
    assert client.put("/api/admin/pack-config", headers=admin, json={**body, "jersey_pct": "x"}).status_code == 400
    assert client.put("/api/admin/pack-config", headers=admin, json={**body, "jersey_pct": 2.5}).json["jersey_pct"] == 2.5
    assert client.put("/api/admin/pack-config", headers=admin, json={"reset": True}).json["jersey_pct"] == cfg["jersey_pct"]


def test_admin_creates_fixed_extra_cards_with_chances(client, admin, seeded, monkeypatch):
    """Figurine extra fisse come le maglie: l'admin le crea con immagine e probabilità; escono in più nelle bustine e
    stanno nell'album. Se sono la versione speciale di un giocatore danno anche il bonus delle carte speciali."""
    import base64
    import io

    from conftest import register
    from PIL import Image

    from app import stickers
    from app.models import ExtraCard, Player, User, UserExtraCard, db
    mario = register(client, "mario@test.it", "Mario")
    me = User.query.filter_by(name="Mario").one()
    buf = io.BytesIO()
    Image.new("RGB", (60, 80), (200, 20, 20)).save(buf, "PNG")
    data = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    # solo l'admin; nome e probabilità controllati; parolacce no
    assert client.post("/api/admin/extras", headers=mario, json={"title": "Il Capitano"}).status_code == 403
    assert client.post("/api/admin/extras", headers=admin, json={"title": "x"}).status_code == 400
    assert client.post("/api/admin/extras", headers=admin, json={"title": "Il merda"}).status_code == 400
    assert client.post("/api/admin/extras", headers=admin, json={"title": "Il Capitano", "pct": 99}).status_code == 400
    player = Player.query.filter(Player.role != "A").first()
    res = client.post("/api/admin/extras", headers=admin, json={"title": "Il Capitano", "label": "Capitano", "pct": 5,
                                                                 "player_id": player.id})
    assert res.status_code == 201, res.json
    cid = res.json["extra"]["id"]
    ExtraCard.query.update({ExtraCard.pct: 100})  # il tetto dell'admin è 20%: qui forzo una bustina fortunata
    db.session.commit()
    # senza immagine non esce
    assert stickers.extra_cards() == []
    url = client.post(f"/api/admin/extras/{cid}/image", headers=admin, json={"image": data}).json["extra"]["image_url"]
    assert url.startswith("/media/extras/") and client.get(url).status_code == 200  # l'immagine si scarica davvero
    assert [c.id for c in stickers.extra_cards()] == [cid]
    # esce in più nella bustina (100%) e finisce nell'album
    monkeypatch.setattr(stickers, "JERSEY_DROP_PCT", 0)
    album = client.get("/api/stickers", headers=mario).json
    assert any(o["kind"] == "extra" and o["name"] == "Il Capitano" and o["pct"] == 100 for o in album["special_odds"])
    pid = album["packs"][0]["id"]
    cards = client.post(f"/api/stickers/packs/{pid}/open", headers=mario).json["cards"]
    extra = next(c for c in cards if c.get("extra") == cid)
    assert extra["new"] and extra["special"]["title"] == "Il Capitano" and extra["player_id"] == player.id
    mine = client.get("/api/stickers", headers=mario).json["extras"]
    assert mine[0]["id"] == cid and mine[0]["count"] == 1
    # versione speciale del giocatore: bonus delle carte speciali (bronzo + 5% senza altre figurine)
    assert stickers.boost_levels(me.id)[player.id][2] is True
    # spenta, non esce più; eliminata sparisce dagli album
    assert client.put(f"/api/admin/extras/{cid}", headers=admin, json={"active": False}).json["extra"]["active"] is False
    assert stickers.extra_cards() == []
    assert client.delete(f"/api/admin/extras/{cid}", headers=admin).status_code == 200
    assert ExtraCard.query.count() == 0 and UserExtraCard.query.count() == 0
    assert client.get("/api/stickers", headers=mario).json["extras"] == []


def test_team_of_the_week_manual_pick(client, admin, seeded):
    ps = [p for p in stickers.collectable_players() if p.role != "A"]
    a, b, c = (p.id for p in ps[:3])
    mid = _totw_match(client, admin, {a: 15, b: 9, c: 4})
    data = client.get("/api/admin/expansions", headers=admin).json
    played = next(m for m in data["totw_matches"] if m["id"] == mid)["players"]
    assert set(played) == {a, b, c}  # nel menu solo chi ha giocato quella partita
    pick = lambda ids: client.post("/api/admin/totw", headers=admin, json={"match_id": mid, "player_ids": ids})
    assert pick([a, b, c]).status_code == 400  # sempre 2: né di più
    assert pick([c]).status_code == 400  # né di meno
    assert pick([a, 999999]).status_code == 400  # giocatore che non esiste
    res = pick([a, c])  # scelti a mano al posto dei 2 migliori
    assert res.status_code == 200 and [x["player_id"] for x in res.json["expansion"]["cards"]] == [a, c]
    res = pick([b, c])  # si può rifare finché non è confermato
    assert [x["player_id"] for x in res.json["expansion"]["cards"]] == [b, c]
    # non si pubblica con meno di 2 giocatori
    exp_id, first = res.json["expansion"]["id"], res.json["expansion"]["cards"][0]["id"]
    client.delete(f"/api/admin/expansions/{exp_id}/cards/{first}", headers=admin)
    assert client.post(f"/api/admin/expansions/{exp_id}/publish", headers=admin).status_code == 400
    res = pick([b, c])
    assert len([e for e in client.get("/api/admin/expansions", headers=admin).json["expansions"] if e["kind"] == "totw"]) == 1
    client.post(f"/api/admin/expansions/{res.json['expansion']['id']}/publish", headers=admin)
    assert pick([a]).status_code == 400  # confermato: non si cambia più


def test_daily_packs_stop_at_four_waiting(client, admin, seeded, monkeypatch):
    """Al massimo 4 bustine in attesa: oltre, quelle regalate ogni giorno non arrivano. Le altre arrivano sempre."""
    from app.models import User
    mario = register(client, "mario@test.it", "Mario")
    uid = User.query.filter_by(email="mario@test.it").first().id
    user = db.session.get(User, uid)
    pending = lambda: Pack.query.filter_by(user_id=uid, opened_at=None).count()
    assert stickers.MAX_PENDING_PACKS == 4
    for day in range(1, 8):  # sette giorni senza aprire niente
        monkeypatch.setattr(stickers, "today_rome", lambda d=day: f"2030-01-0{d}")
        stickers.ensure_daily(user)
    assert pending() == 4
    assert client.get("/api/stickers", headers=mario).json["pending_cap"] == 4
    # quelle regalate dall'admin e quelle delle giocate vinte arrivano comunque
    assert client.post("/api/admin/stickers/gift", headers=admin, json={"user_ids": [uid], "count": 3}).status_code == 200
    assert pending() == 7
    # aprendone una torna spazio, ma solo quando la prossima finestra la regala (non si recuperano i giorni saltati)
    for p in Pack.query.filter_by(user_id=uid, opened_at=None).all()[:6]:
        client.post(f"/api/stickers/packs/{p.id}/open", headers=mario)
    assert pending() == 1
    monkeypatch.setattr(stickers, "today_rome", lambda: "2030-01-09")
    stickers.ensure_daily(user)
    assert pending() == 2  # una sola per il giorno nuovo, non quelle dei giorni saltati
    stickers.ensure_daily(user)
    assert pending() == 2  # mai due nello stesso giorno


def test_team_of_the_week_cards_can_be_traded(client, admin, seeded):
    """Due carte del Team of the Week si scambiano come le figurine: un doppione per un doppione."""
    from app.models import UserExpansionCard, User
    ps = [p for p in stickers.collectable_players() if p.role != "A"]
    a, b, c = (p.id for p in ps[:3])
    mid1 = _totw_match(client, admin, {a: 15, b: 9, c: 4})
    e1 = next(e for e in client.get("/api/admin/expansions", headers=admin).json["expansions"] if e["kind"] == "totw")
    client.post(f"/api/admin/expansions/{e1['id']}/publish", headers=admin)
    mid2 = _totw_match(client, admin, {c: 20, b: 12, a: 1})
    e2 = client.post("/api/admin/totw", headers=admin, json={"match_id": mid2}).json["expansion"]
    client.post(f"/api/admin/expansions/{e2['id']}/publish", headers=admin)
    cards = [x["id"] for x in client.get("/api/admin/expansions", headers=admin).json["expansions"]
             if x["kind"] == "totw" for x in x["cards"]]
    c1, c2 = cards[0], cards[-1]
    assert c1 != c2
    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")
    uid = lambda e: User.query.filter_by(email=e).first().id
    m, l = uid("mario@test.it"), uid("luigi@test.it")
    market = lambda h: client.get("/api/stickers/trades?kind=totw", headers=h).json
    propose = lambda h, to, give, want: client.post("/api/stickers/trades", headers=h,
                                                   json={"kind": "totw", "to_user_id": publicid.of(to), "give": give, "want": want})
    # senza doppioni non si scambia
    db.session.add(UserExpansionCard(user_id=m, card_id=c1, count=1))
    db.session.add(UserExpansionCard(user_id=l, card_id=c2, count=1))
    db.session.commit()
    assert propose(mario, l, c1, c2).status_code == 400
    # con un doppione a testa sì
    UserExpansionCard.query.filter_by(user_id=m, card_id=c1).update({"count": 2})
    UserExpansionCard.query.filter_by(user_id=l, card_id=c2).update({"count": 2})
    db.session.commit()
    mk = market(mario)["market"]
    assert mk["my_dupes"] == [c1] and [o["name"] for o in mk["others"]] == ["Luigi"] and mk["others"][0]["useful"] == [c2]
    assert propose(mario, m, c1, c2).status_code == 400  # non con se stessi
    assert propose(mario, l, c1, c1).status_code == 400
    res = propose(mario, l, c1, c2)
    assert res.status_code == 201, res.json
    assert propose(mario, l, c1, c2).status_code == 400  # già proposta
    inc = client.get("/api/stickers/trades?kind=totw", headers=luigi).json["trades"]["incoming"]
    assert len(inc) == 1 and inc[0]["kind"] == "totw" and inc[0]["give"]["special"]["theme"] == "totw" and inc[0]["give"]["have"] is False
    # si accetta: le due carte cambiano di mano
    assert client.post(f"/api/stickers/trades/{inc[0]['id']}/accept", headers=luigi).status_code == 200
    rows = {(r.user_id, r.card_id): r.count for r in UserExpansionCard.query.filter(UserExpansionCard.user_id.in_([m, l]))}
    assert rows[(m, c1)] == 1 and rows[(m, c2)] == 1 and rows[(l, c2)] == 1 and rows[(l, c1)] == 1
    hist = client.get("/api/stickers/trades?kind=totw", headers=mario).json["trades"]["history"]
    assert hist[0]["status"] == "accepted" and hist[0]["kind"] == "totw"
    # le figurine normali continuano a funzionare accanto
    assert client.get("/api/stickers/trades", headers=mario).json["market"]["rarity"] == 0


def test_wishes_for_team_of_the_week_cards(client, admin, seeded):
    """Il cuore «cerco» anche sulle carte del Team of the Week: i compagni lo vedono negli scambi."""
    from app.models import UserExpansionCard, User, WishCard
    ps = [p for p in stickers.collectable_players() if p.role != "A"]
    a, b, c = (p.id for p in ps[:3])
    _totw_match(client, admin, {a: 15, b: 9, c: 4})
    e1 = next(e for e in client.get("/api/admin/expansions", headers=admin).json["expansions"] if e["kind"] == "totw")
    client.post(f"/api/admin/expansions/{e1['id']}/publish", headers=admin)
    c1, c2 = (x["id"] for x in e1["cards"])
    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")
    m, l = (User.query.filter_by(email=e).first().id for e in ("mario@test.it", "luigi@test.it"))
    wish = lambda h, cid: client.post("/api/stickers/wishes", headers=h, json={"card_id": cid})
    assert wish(mario, 999999).status_code == 400  # carta che non esiste
    # il raccoglitore mostra anche le carte che non ho, con il cuore spento
    binder = client.get("/api/stickers", headers=mario).json["totw"]
    assert binder["total"] == 2 and all(not x["wished"] for x in binder["cards"])
    r = wish(mario, c1)
    assert r.status_code == 200 and r.json["on"] is True and r.json["card_wishes"] == [c1]
    assert [x["wished"] for x in client.get("/api/stickers", headers=mario).json["totw"]["cards"]] == [True, False]
    # Luigi ha il doppione di c1: nel mercato vede che Mario lo cerca
    db.session.add(UserExpansionCard(user_id=l, card_id=c1, count=2))
    db.session.commit()
    mk = client.get("/api/stickers/trades?kind=totw", headers=luigi).json["market"]
    assert mk["others"][0]["name"] == "Mario" and mk["others"][0]["wishes"] == [c1] and mk["others"][0]["wants_from_me"] == [c1]
    assert mk["wanted_by"] == {str(c1): ["Mario"]}
    # una carta che ho già non si cerca
    db.session.add(UserExpansionCard(user_id=m, card_id=c2, count=1))
    db.session.commit()
    assert wish(mario, c2).status_code == 400
    # di nuovo il cuore lo toglie
    assert wish(mario, c1).json["on"] is False and client.get("/api/stickers", headers=mario).json["card_wishes"] == []
    # quando la ottengo, il desiderio sparisce da solo
    wish(mario, c1)
    db.session.add(UserExpansionCard(user_id=m, card_id=c1, count=1))
    db.session.commit()
    assert client.get("/api/stickers", headers=mario).json["card_wishes"] == []
    assert WishCard.query.filter_by(user_id=m).count() == 1  # la riga resta ma non conta più


def test_full_art_images_fill_the_card(client, admin, seeded):
    """Un'illustrazione piena (con il suo sfondo) riempie la carta; un soggetto su sfondo piatto o trasparente no."""
    def png(img):
        buf = io.BytesIO()
        img.save(buf, "PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    full = Image.new("RGB", (400, 400))  # sfondo a sfumatura: niente da togliere
    for x in range(400):
        for y in range(400):
            full.putpixel((x, y), (120 + x // 4, 30 + y // 8, 60 + (x + y) // 10))
    cid = client.post("/api/admin/extras", headers=admin, json={"title": "Stemma"}).json["extra"]["id"]
    url = client.post(f"/api/admin/extras/{cid}/image", headers=admin, json={"image": png(full)}).json["extra"]["image_url"]
    assert "-full." in url
    saved = Image.open(io.BytesIO(client.get(url).data)).convert("RGBA")
    assert saved.size == (720, 960) and saved.getpixel((3, 3))[3] == 255 and saved.getpixel((716, 956))[3] == 255  # riempie tutto
    # soggetto trasparente: resta al centro con i margini trasparenti, niente «-full»
    alpha = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
    for x in range(120, 280):
        for y in range(80, 330):
            alpha.putpixel((x, y), (190, 20, 40, 255))
    url2 = client.post(f"/api/admin/extras/{cid}/image", headers=admin, json={"image": png(alpha)}).json["extra"]["image_url"]
    assert "-full." not in url2
    saved2 = Image.open(io.BytesIO(client.get(url2).data)).convert("RGBA")
    assert saved2.getpixel((3, 3))[3] == 0


def test_icon_cards_black_and_white_with_only_name_and_avatar(client, admin, seeded, monkeypatch):
    """Una carta Icon si crea con solo nome e avatar: l'avatar diventa bianco e nero (con la sua maglia), la carta
    esce in più nelle bustine, al massimo una a bustina."""
    from PIL import Image as PI
    mario = register(client, "mario@test.it", "Mario")
    assert client.post("/api/admin/extras", headers=mario, json={"kind": "icon", "title": "Zeta Leggenda"}).status_code == 403
    assert client.post("/api/admin/extras", headers=admin, json={"kind": "icon", "title": "x"}).status_code == 400
    res = client.post("/api/admin/extras", headers=admin, json={"kind": "icon", "title": "Zeta Leggenda", "label": "ignorata"})
    assert res.status_code == 201 and res.json["extra"]["kind"] == "icon" and res.json["extra"]["label"] == ""
    cid = res.json["extra"]["id"]
    # avatar a colori su sfondo verde: sfondo tolto, soggetto in bianco e nero
    img = PI.new("RGB", (400, 500), (0, 177, 64))
    for x in range(100, 300):
        for y in range(120, 500):
            img.putpixel((x, y), (200, 30, 40))  # maglia rossa
    for x in range(160, 240):
        for y in range(40, 130):
            img.putpixel((x, y), (230, 190, 160))  # volto
    buf = io.BytesIO()
    img.save(buf, "PNG")
    data = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    url = client.post(f"/api/admin/extras/{cid}/image", headers=admin, json={"image": data}).json["extra"]["image_url"]
    out = PI.open(io.BytesIO(client.get(url).data)).convert("RGBA")
    assert out.size == (720, 960) and out.getpixel((3, 3))[3] == 0  # sfondo tolto
    opaque = [out.getpixel((x, y)) for x in range(0, 720, 20) for y in range(0, 960, 20) if out.getpixel((x, y))[3] == 255]
    assert opaque and all(abs(r - g) < 14 and abs(g - b) < 22 for r, g, b, _ in opaque)  # in bianco e nero (velo caldo)
    # esce nelle bustine e finisce nell'album con il tema Icon
    from app.models import ExtraCard
    ExtraCard.query.update({ExtraCard.pct: 100})
    db.session.commit()
    monkeypatch.setattr(stickers, "JERSEY_DROP_PCT", 0)
    album = client.get("/api/stickers", headers=mario).json
    assert any(o["kind"] == "icon" and o["name"] == "Zeta Leggenda" for o in album["special_odds"])
    cards = client.post(f"/api/stickers/packs/{album['packs'][0]['id']}/open", headers=mario).json["cards"]
    icon = next(c for c in cards if c.get("extra") == cid)
    assert icon["special"]["theme"] == "icon" and icon["special"]["title"] == "Zeta Leggenda" and icon["player_id"] is None
    assert [e["kind"] for e in client.get("/api/stickers", headers=mario).json["extras"]] == ["icon"]


def test_best_card_for_the_home_showcase(client, admin, seeded):
    """La vetrina della Home mostra la carta di maggior valore: Icon > maglia > extra > Team of the Week > normali per rarità."""
    from app.models import ExtraCard, User, UserExtraCard, UserSticker
    mario = register(client, "mario@test.it", "Mario")
    uid = User.query.filter_by(email="mario@test.it").first().id
    best = lambda: client.get("/api/stickers/best", headers=mario).json
    assert best()["card"] is None  # ancora niente
    ps = [p for p in stickers.collectable_players() if p.role != "A"]
    db.session.add(UserSticker(user_id=uid, player_id=ps[3].id, rarity=0, count=1))
    db.session.add(UserSticker(user_id=uid, player_id=ps[2].id, rarity=2, count=1))
    db.session.add(UserSticker(user_id=uid, player_id=ps[1].id, rarity=2, count=1))
    db.session.commit()
    b = best()
    assert b["card"]["rarity"] == 2 and b["card"]["section"] == "album" and b["player"]["id"] == min((ps[1], ps[2]), key=lambda p: (p.number, p.id)).id
    # un'extra vale più di una figurina normale, un'Icon più di un'extra
    extra = ExtraCard(title="Extra", label="Extra", image="extras/x.png", pct=1)
    icon = ExtraCard(title="Leggenda", label="", image="extras/y.png", pct=1, kind="icon")
    db.session.add_all([extra, icon])
    db.session.commit()
    db.session.add(UserExtraCard(user_id=uid, card_id=extra.id, count=1))
    db.session.commit()
    assert best()["card"]["section"] == "extra" and best()["card"]["special"]["theme"] == "diamante"
    db.session.add(UserExtraCard(user_id=uid, card_id=icon.id, count=1))
    db.session.commit()
    b = best()
    assert b["card"]["section"] == "icon" and b["card"]["special"]["theme"] == "icon" and b["card"]["special"]["title"] == "Leggenda" and b["player"] is None


def test_user_can_pick_the_showcase_card(client, admin, seeded):
    """La vetrina mostra la carta scelta (anche non la più rara); senza scelta la più preziosa."""
    from app.models import User, UserSticker
    mario = register(client, "mario@test.it", "Mario")
    uid = User.query.filter_by(email="mario@test.it").first().id
    ps = [p for p in stickers.collectable_players() if p.role != "A"]
    db.session.add_all([UserSticker(user_id=uid, player_id=ps[0].id, rarity=0, count=1),
                        UserSticker(user_id=uid, player_id=ps[1].id, rarity=3, count=1)])
    db.session.commit()
    best = lambda: client.get("/api/stickers/best", headers=mario).json
    assert best()["card"]["rarity"] == 3 and best()["card"]["chosen"] is False
    opts = client.get("/api/stickers/showcase", headers=mario).json["cards"]
    assert [c["key"] for c in opts] == [f"s:{ps[1].id}:3", f"s:{ps[0].id}:0"]
    assert client.put("/api/stickers/showcase", json={"key": f"s:{ps[0].id}:0"}, headers=mario).json["card"]["key"] == f"s:{ps[0].id}:0"
    assert best()["card"]["rarity"] == 0 and best()["card"]["chosen"] is True
    assert client.put("/api/stickers/showcase", json={"key": f"s:{ps[2].id}:1"}, headers=mario).status_code == 400  # non ce l'ha
    assert client.put("/api/stickers/showcase", json={"key": None}, headers=mario).json["card"]["rarity"] == 3
