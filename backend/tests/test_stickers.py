"""Figurine: avatar dalla foto, bustina del giorno, apertura, bustine per le giocate vinte, obiettivi."""
import base64
import io

from PIL import Image
from conftest import register
from test_extras import _open, _opts, _settle

from app import stickers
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
    assert stickers.PACK_SIZE == 2 and len({c["player_id"] for c in res["cards"]}) == 2  # 2 giocatori diversi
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
    assert stickers.SLOT_ODDS == [(60, 30, 9.5, 0.5), (55, 25, 15, 5)]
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
    luigi_offer = next(o for o in market["others"] if o["user_id"] == l)
    assert luigi_offer["dupes"] == [b.id] and luigi_offer["useful"] == [b.id]
    post = lambda h, **kw: client.post("/api/stickers/trades", headers=h, json={"to_user_id": l, "rarity": 1, "give": a.id, "want": b.id, **kw})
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
    t2 = client.post("/api/stickers/trades", headers=mario, json={"to_user_id": l, "rarity": 1, "give": a.id, "want": b.id})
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
    assert client.post("/api/admin/stickers/gift", headers=admin, json={"count": 2}).status_code == 400  # a chi?
    assert client.post("/api/admin/stickers/gift", headers=admin, json={"user_ids": [m], "count": 50}).status_code == 400
    everyone = client.post("/api/admin/stickers/gift", headers=admin, json={"all": True, "count": 1}).json
    assert everyone["users"] == User.query.count()
    # profilo pubblico: album e obiettivi, niente email
    pack = Pack.query.filter_by(user_id=m, opened_at=None).first()
    client.post(f"/api/stickers/packs/{pack.id}/open", headers=mario)
    prof = client.get(f"/api/users/{m}/profile", headers=luigi).json
    assert prof["user"] == {"id": m, "name": "Mario"} and prof["is_me"] is False
    assert prof["album"]["distinct"] == 2 and "email" not in str(prof)
    assert any(a["name"] == "Collezionista" for a in prof["achievements"])
