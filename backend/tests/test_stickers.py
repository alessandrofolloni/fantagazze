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
    assert len(album["packs"]) == 1 and album["packs"][0]["reason"] == "daily"
    assert client.get("/api/stickers", headers=mario).json["packs"] == album["packs"]  # una sola al giorno
    assert client.get("/api/me", headers=mario).json["user"]["packs"] == 1
    pid = album["packs"][0]["id"]
    assert client.post(f"/api/stickers/packs/{pid}/open", headers=admin).status_code == 400  # non è sua
    res = client.post(f"/api/stickers/packs/{pid}/open", headers=mario).json
    assert len(res["cards"]) == stickers.PACK_SIZE
    assert [c["rarity"] for c in res["cards"]] == sorted(c["rarity"] for c in res["cards"])
    assert stickers.PACK_SIZE == 2 and len({c["player_id"] for c in res["cards"]}) == 2  # 2 giocatori diversi
    assert sum(res["album"]["owned"].values()) == stickers.PACK_SIZE and res["album"]["packs"] == []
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
