"""Figurine dei giocatori: 4 rarità per ognuno, bustine (una al giorno + una per ogni giocata vinta) e avatar
fatti dalla foto (ritagliata e ritoccata, stile figurine dei calciatori) o caricati già pronti."""
import base64
import binascii
import hashlib
import io
import json
import random
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from flask import current_app
from PIL import Image, ImageOps

from .models import Bet, MultipleLeg, Pack, Player, UserSticker, db, utcnow

ROME = ZoneInfo("Europe/Rome")
# chiave, nome, probabilità media (%): sempre più rare
RARITIES = [("bronzo", "Bronzo", 57.5), ("argento", "Argento", 27.5), ("oro", "Oro", 12.25), ("platino", "Platino", 2.75)]
# ogni bustina: 2 figurine di 2 giocatori diversi, ognuna con le sue probabilità (bronzo, argento, oro, platino):
# la prima quasi sempre bronzo o argento, la seconda con più possibilità di oro e platino.
# Le medie qui sopra sono la media delle due.
SLOT_ODDS = [(60, 30, 9.5, 0.5), (55, 25, 15, 5)]
PACK_SIZE = len(SLOT_ODDS)
MAX_UPLOAD = 6 * 1024 * 1024  # foto già ridotta dal telefono: qualche centinaio di KB
_rng = random.SystemRandom()

# ---------- file ----------


def upload_dir():
    path = Path(current_app.config["UPLOAD_DIR"])
    (path / "avatars").mkdir(parents=True, exist_ok=True)
    (path / "photos").mkdir(parents=True, exist_ok=True)
    return path


def decode_image(data_url):
    """Immagine mandata come data URL (base64) dal browser."""
    if not isinstance(data_url, str) or "," not in data_url:
        raise ValueError("Immagine mancante")
    try:
        raw = base64.b64decode(data_url.split(",", 1)[1], validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("Immagine non valida")
    if len(raw) > MAX_UPLOAD:
        raise ValueError("Immagine troppo grande")
    try:
        img = Image.open(io.BytesIO(raw))
        img.load()
    except Exception:
        raise ValueError("Formato immagine non riconosciuto")
    return ImageOps.exif_transpose(img), raw


# ---------- avatar ----------

AVATAR_SIZE = (360, 480)  # verticale 3:4, come una figurina


def cartoon_cutout(cut):
    """Giocatore già scontornato (PNG trasparente): ritocco leggero solo sulla persona, poi in basso al centro
    di una tela 360x480 trasparente, come nelle figurine dei calciatori. La grafica (sfondo, numero, nome) la
    disegna la figurina."""
    cut = cut.convert("RGBA")
    box = cut.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()
    if box:
        cut = cut.crop(box)
    alpha = cut.getchannel("A")
    rgb = portrait_filter(cut.convert("RGB"))
    rgb.putalpha(alpha)
    W, H = AVATAR_SIZE
    scale = min(W / rgb.width, H * 0.96 / rgb.height)
    rgb = rgb.resize((max(1, int(rgb.width * scale)), max(1, int(rgb.height * scale))), Image.LANCZOS)
    canvas = Image.new("RGBA", AVATAR_SIZE, (0, 0, 0, 0))
    canvas.alpha_composite(rgb, ((W - rgb.width) // 2, H - rgb.height))
    return canvas


def portrait(photo):
    """Foto non scontornata (caricata dal telefono): ritagliata 3:4 e leggermente cartonizzata."""
    img = ImageOps.fit(photo.convert("RGB"), AVATAR_SIZE, Image.LANCZOS, centering=(0.5, 0.35))
    return portrait_filter(img)


def portrait_filter(img):
    """Leggermente cartonizzata: pelle e superfici più lisce, colori più pieni e un contorno sottile, ma il viso
    resta quello della foto (stile figurina, simil-realistico)."""
    from PIL import ImageEnhance, ImageFilter
    img = ImageOps.autocontrast(img.convert("RGB"), cutoff=1)
    # superfici lisce mantenendo i bordi: mediana ripetuta, poi un po' di dettaglio originale
    smooth = img
    for _ in range(3):
        smooth = smooth.filter(ImageFilter.MedianFilter(5))
    flat = smooth.quantize(colors=40, method=Image.Quantize.MEDIANCUT).convert("RGB")
    paint = Image.blend(Image.blend(img, smooth, 0.65), flat, 0.35)
    # contorni sottili e leggeri sui tratti principali
    gray = ImageOps.grayscale(smooth)
    edges = gray.filter(ImageFilter.FIND_EDGES).filter(ImageFilter.GaussianBlur(0.6))
    edges = edges.point(lambda v: min(255, int(max(0, v - 18) * 2.2)))
    ink = Image.new("RGB", paint.size, (40, 26, 30))
    paint = Image.composite(ink, paint, edges.point(lambda v: int(v * 0.55)))
    paint = ImageEnhance.Color(paint).enhance(1.3)
    paint = ImageEnhance.Contrast(paint).enhance(1.12)
    return ImageEnhance.Sharpness(paint).enhance(1.15)


def _border(img):
    """Pixel del bordo dell'immagine (per capire com'è lo sfondo)."""
    w, h = img.size
    px = img.load()
    step = max(1, min(w, h) // 60)
    pts = [(x, y) for x in range(0, w, step) for y in (0, h - 1)] + [(x, y) for y in range(0, h, step) for x in (0, w - 1)]
    return [px[x, y] for x, y in pts]


def remove_background(img):
    """Toglie lo sfondo dalle immagini già pronte (per esempio fatte con un'AI):
    - già trasparente: resta com'è;
    - sfondo verde tipo green screen: tolto con il chroma key, togliendo anche il riflesso verde sui bordi;
    - sfondo a tinta unita: tolto riempiendo dai bordi le zone di quel colore.
    Restituisce l'immagine RGBA e come è stato tolto ("", "verde", "tinta unita")."""
    from PIL import ImageChops, ImageDraw, ImageFilter
    img = img.convert("RGBA")
    alpha = img.getchannel("A")
    if alpha.getextrema()[0] < 200 and sum(1 for p in _border(img) if p[3] < 128) > 10:
        return img, ""
    rgb = img.convert("RGB")
    border = _border(rgb)
    greenish = sum(1 for r, g, b in border if g > 110 and g > r * 1.35 and g > b * 1.35)
    if greenish > len(border) * 0.6:
        r, g, b = rgb.split()
        rb = ImageChops.lighter(r, b)
        green = ImageChops.subtract(g, rb)  # quanto il pixel è "più verde" del resto
        mask = green.point(lambda v: 255 if v < 28 else max(0, 255 - (v - 28) * 7))
        mask = mask.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
        g2 = ImageChops.darker(g, ImageChops.add(rb, Image.new("L", g.size, 12)))  # niente alone verde
        out = Image.merge("RGBA", (r, g2, b, mask))
        return out, "verde"
    ref = border[0]
    close = sum(1 for p in border if sum(abs(a - c) for a, c in zip(p, ref)) < 60)
    if close > len(border) * 0.8:
        marker = (255, 0, 255)
        work = rgb.copy()
        w, h = work.size
        for xy in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
            if sum(abs(a - c) for a, c in zip(work.getpixel(xy), marker)):
                ImageDraw.floodfill(work, xy, marker, thresh=45)
        r, g, b = work.split()
        hit = ImageChops.multiply(ImageChops.multiply(r.point(lambda v: 255 if v == 255 else 0),
                                                      g.point(lambda v: 255 if v == 0 else 0)),
                                  b.point(lambda v: 255 if v == 255 else 0))
        mask = ImageChops.invert(hit).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
        out = rgb.convert("RGBA")
        out.putalpha(mask)
        return out, "tinta unita"
    return img, ""


def place_bottom(cut):
    """Persona scontornata in basso al centro di una tela 360x480 trasparente."""
    cut = cut.convert("RGBA")
    box = cut.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()
    if box:
        cut = cut.crop(box)
    W, H = AVATAR_SIZE
    scale = min(W / cut.width, H * 0.96 / cut.height)
    cut = cut.resize((max(1, int(cut.width * scale)), max(1, int(cut.height * scale))), Image.LANCZOS)
    canvas = Image.new("RGBA", AVATAR_SIZE, (0, 0, 0, 0))
    canvas.alpha_composite(cut, ((W - cut.width) // 2, H - cut.height))
    return canvas


def build_avatar(face, ready=False):
    """Avatar della figurina (PNG 360x480). ready: immagine già pronta (per esempio fatta con un'AI esterna con la
    nostra maglia), usata così com'è senza tagliarla; altrimenti la foto ritoccata."""
    if ready == "cutout":
        return cartoon_cutout(face)
    if ready:
        cut, how = remove_background(face)
        if how or cut.getchannel("A").getextrema()[0] < 200:
            return place_bottom(cut)  # sfondo tolto: il giocatore sta sopra lo sfondo della figurina
        canvas = Image.new("RGBA", AVATAR_SIZE, (0, 0, 0, 0))
        img = ImageOps.contain(face.convert("RGBA"), AVATAR_SIZE, Image.LANCZOS)
        canvas.alpha_composite(img, ((AVATAR_SIZE[0] - img.width) // 2, AVATAR_SIZE[1] - img.height))
        return canvas
    return portrait(face).convert("RGBA")


def save_avatar(player, image, raw, ready=False):
    """Salva foto e avatar del giocatore (nomi con impronta: niente cache vecchia, non indovinabili)."""
    folder = upload_dir()
    digest = hashlib.sha1(raw).hexdigest()[:12]
    photo_name = f"photos/{player.id}-{digest}{'-pronto' if ready else ''}.png"
    image.convert("RGBA" if ready else "RGB").save(folder / photo_name)
    player.photo = photo_name
    avatar = build_avatar(image, ready=ready)
    buf = io.BytesIO()
    avatar.save(buf, "PNG", optimize=True)
    name = f"avatars/{player.id}-{hashlib.sha1(buf.getvalue()).hexdigest()[:12]}.png"
    (folder / name).write_bytes(buf.getvalue())
    player.avatar = name


def remove_avatar(player):
    player.photo = None
    player.avatar = None


# ---------- bustine ----------


def today_rome():
    return datetime.now(ROME).date().isoformat()


def next_daily_at():
    """Quando arriva la prossima bustina del giorno: la mezzanotte italiana di domani (in UTC, ISO)."""
    from datetime import time, timedelta, timezone
    tomorrow = datetime.now(ROME).date() + timedelta(days=1)
    return datetime.combine(tomorrow, time(0, 0), tzinfo=ROME).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def ensure_daily(user):
    """La bustina del giorno: compare la prima volta che l'utente apre l'album (o l'app) quel giorno."""
    source = f"daily:{user.id}:{today_rome()}"
    if not Pack.query.filter_by(source=source).first():
        db.session.add(Pack(user_id=user.id, reason="daily", note="Bustina del giorno", source=source))
        db.session.commit()


def grant_for_wins(match):
    """A giornata chiusa: una bustina per ogni giocata vinta (singola o multipla). Mai due per la stessa."""
    label = f"vs {match.opponent.name}"
    sources = {p.source for p in Pack.query.filter(Pack.source.like("bet:%") | Pack.source.like("multi:%"))}
    option_ids = [o.id for o in match.options]
    for bet in Bet.query.filter(Bet.option_id.in_(option_ids), Bet.status == "won"):
        src = f"bet:{bet.id}"
        if src not in sources:
            db.session.add(Pack(user_id=bet.user_id, reason="win", source=src,
                                note=f"Giocata vinta {label}: {bet.option.label}"[:200]))
    multis = {leg.multiple for leg in MultipleLeg.query.filter(MultipleLeg.option_id.in_(option_ids))}
    for m in multis:
        src = f"multi:{m.id}"
        if m.status == "won" and src not in sources:
            db.session.add(Pack(user_id=m.user_id, reason="win", source=src,
                                note=f"Multipla vinta da {len(m.legs)} scommesse"))


def collectable_players():
    return Player.query.filter(Player.active.is_(True)).order_by(Player.number, Player.name).all()


def draw_rarity(odds=None):
    weights = odds or [w for _, _, w in RARITIES]
    roll = _rng.uniform(0, sum(weights))
    for i, weight in enumerate(weights):
        roll -= weight
        if roll <= 0:
            return i
    return 0


def open_pack(pack):
    """Apre la bustina: una figurina per ogni posto (SLOT_ODDS), di giocatori diversi. Segna le nuove."""
    if pack.opened_at:
        raise ValueError("Bustina già aperta")
    players = collectable_players()
    if not players:
        raise ValueError("La rosa è vuota: non ci sono figurine da trovare")
    owned = {(s.player_id, s.rarity): s for s in UserSticker.query.filter_by(user_id=pack.user_id)}
    cards = []
    picked = _rng.sample(players, min(len(players), PACK_SIZE))
    for slot, odds in enumerate(SLOT_ODDS[:len(picked)]):
        player = picked[slot]
        rarity = draw_rarity(odds)
        row = owned.get((player.id, rarity))
        new = row is None
        if new:
            row = UserSticker(user_id=pack.user_id, player_id=player.id, rarity=rarity, count=0)
            db.session.add(row)
            owned[(player.id, rarity)] = row
        row.count += 1
        cards.append({"player_id": player.id, "rarity": rarity, "new": new, "slot": slot})
    # le più rare per ultime: l'animazione tiene la sorpresa
    cards.sort(key=lambda c: c["rarity"])
    pack.opened_at = utcnow()
    pack.contents_json = json.dumps(cards)
    return cards


def collection(user):
    """Album dell'utente: giocatori, figurine trovate e bustine da aprire."""
    players = collectable_players()
    owned = {f"{s.player_id}:{s.rarity}": s.count for s in UserSticker.query.filter_by(user_id=user.id)}
    ids = {p.id for p in players}
    distinct = sum(1 for k in owned if int(k.split(":")[0]) in ids)
    total = len(players) * len(RARITIES)
    packs = Pack.query.filter_by(user_id=user.id, opened_at=None).order_by(Pack.created_at).all()
    return {
        "players": [{"id": p.id, "name": p.name, "number": p.number, "role": p.role,
                     "avatar_url": f"/media/{p.avatar}" if p.avatar else None} for p in players],
        "rarities": [{"key": k, "label": label, "chance": w} for k, label, w in RARITIES],
        "owned": owned,
        "distinct": distinct,
        "total": total,
        "packs": [p.to_dict() for p in packs],
        "pack_size": PACK_SIZE,
        "slot_odds": SLOT_ODDS,
        "next_daily_at": next_daily_at(),
    }


def counters():
    """Contatori per gli obiettivi della collezione, per utente."""
    players = {p.id for p in collectable_players()}
    n = len(players)
    out = {}
    rows = UserSticker.query.all()
    by_user = {}
    for s in rows:
        if s.player_id in players:
            by_user.setdefault(s.user_id, set()).add((s.player_id, s.rarity))
    opened = dict(db.session.query(Pack.user_id, db.func.count()).filter(Pack.opened_at.isnot(None)).group_by(Pack.user_id))
    for uid in set(by_user) | set(opened):
        have = by_user.get(uid, set())
        per_player = {}
        for pid, r in have:
            per_player.setdefault(pid, set()).add(r)
        total = n * len(RARITIES)
        out[uid] = {
            "packs_opened": opened.get(uid, 0),
            "stk_distinct": len(have),
            "stk_epic": sum(1 for _, r in have if r >= 2),
            "stk_legend": sum(1 for _, r in have if r == 3),
            "stk_commons_pct": (100 * sum(1 for pid in players if (pid, 0) in have) // n) if n else 0,
            "stk_player4": 1 if any(len(rs) == len(RARITIES) for rs in per_player.values()) else 0,
            "stk_pct": (100 * len(have) // total) if total else 0,
        }
    return out
