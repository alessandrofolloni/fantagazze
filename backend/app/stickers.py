"""Figurine dei giocatori: 4 rarità per ognuno, bustine (una al giorno + una per ogni giocata vinta) e avatar
fatti dalla foto (ritagliata e ritoccata, stile figurine dei calciatori) o caricati già pronti."""
import base64
import binascii
import hashlib
import io
import json
import random
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from flask import current_app
from PIL import Image, ImageOps

from . import moderation, publicid
from .models import (WishCard, Wish, Bet, Expansion, ExpansionCard, MultipleLeg, Pack, Player, Setting, Trade, User,
                     ExtraCard, UserExpansionCard, UserExtraCard, UserJersey, UserSticker, db, utcnow)

ROME = ZoneInfo("Europe/Rome")
# chiave, nome, probabilità media (%): sempre più rare
RARITIES = [("bronzo", "Bronzo", 57.5), ("argento", "Argento", 27.5), ("oro", "Oro", 12.25), ("platino", "Platino", 2.75)]
# ogni bustina ha N figurine (di base 3) di giocatori diversi, ognuna con le sue probabilità (bronzo, argento, oro,
# platino): la prima quasi sempre bronzo o argento, le ultime con più possibilità di oro e platino. L'admin cambia
# numero di carte e probabilità di ogni carta (vedi pack_config).
DEFAULT_SLOT_ODDS = [(60, 30, 9.5, 0.5), (55, 28, 14, 3), (50, 28, 16, 6)]
SLOT_ODDS = DEFAULT_SLOT_ODDS  # per i valori di base
PACK_SIZE = len(DEFAULT_SLOT_ODDS)
MAX_PACK_CARDS = 6
MAX_UPLOAD = 6 * 1024 * 1024  # foto già ridotta dal telefono: qualche centinaio di KB
_rng = random.SystemRandom()
Image.MAX_IMAGE_PIXELS = 40_000_000  # niente immagini enormi fatte apposta per bloccare il server

# figurine diamante della maglia da gioco: una per casa, una per trasferta, circa 1 bustina su 150
JERSEYS = {"home": "Maglia casa", "away": "Maglia trasferta"}
JERSEY_DROP_PCT = 100 / 150  # valore di base
MAX_JERSEY_PCT = 20  # tetto: oltre non sarebbe più «rarissima»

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
    img = ImageOps.exif_transpose(img)
    moderation.check_image(img)  # con la chiave dell'AI: niente immagini inadatte
    return img, raw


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


MIN_PACK_HOURS = 6  # più spesso di così no: le bustine perderebbero valore


def pack_hours():
    """Ogni quante ore l'app regala una bustina (24 = una al giorno, dalla mezzanotte italiana)."""
    row = db.session.get(Setting, "pack_hours")
    try:
        return max(MIN_PACK_HOURS, min(24 * 7, int(row.value))) if row else 24
    except ValueError:
        return 24


def set_pack_hours(hours):
    hours = int(hours)
    if hours < MIN_PACK_HOURS:
        raise ValueError(f"Almeno {MIN_PACK_HOURS} ore tra una bustina e l'altra")
    if hours > 24 * 7:
        raise ValueError("Al massimo una a settimana")
    row = db.session.get(Setting, "pack_hours") or Setting(key="pack_hours", value="24")
    row.value = str(hours)
    db.session.add(row)
    db.session.commit()
    return hours


def _slot(hours):
    """Numero della finestra in corso: ogni `hours` ore ne comincia una nuova (con 24, il giorno italiano)."""
    if hours == 24:
        return today_rome()
    return str(int(datetime.now(timezone.utc).timestamp() // (hours * 3600)))


def next_daily_at():
    """Quando arriva la prossima bustina regalata (in UTC, ISO)."""
    from datetime import time, timedelta
    hours = pack_hours()
    if hours == 24:
        tomorrow = datetime.now(ROME).date() + timedelta(days=1)
        return datetime.combine(tomorrow, time(0, 0), tzinfo=ROME).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    nxt = (int(datetime.now(timezone.utc).timestamp() // (hours * 3600)) + 1) * hours * 3600
    return datetime.fromtimestamp(nxt, timezone.utc).isoformat().replace("+00:00", "Z")


MAX_PENDING_PACKS = 4  # bustine in attesa oltre le quali non ne arrivano di nuove regalate ogni giorno


def ensure_daily(user):
    """La bustina del giorno: compare la prima volta che l'utente apre l'app quel giorno. La prima volta in
    assoluto arriva anche una bustina di benvenuto, una sola per persona."""
    added = False
    welcome = f"welcome:{user.id}"
    if not Pack.query.filter_by(source=welcome).first():
        db.session.add(Pack(user_id=user.id, reason="gift", note="Bustina di benvenuto: in regalo per iniziare l'album",
                            source=welcome))
        added = True
    # al massimo MAX_PENDING_PACKS bustine in attesa: oltre, quelle regalate ogni giorno non arrivano finché non se ne
    # apre qualcuna (quelle guadagnate con le giocate vinte e quelle regalate dall'admin arrivano sempre)
    room = MAX_PENDING_PACKS - Pack.query.filter_by(user_id=user.id, opened_at=None).count()
    source = f"daily:{user.id}:{_slot(pack_hours())}"
    if room > 0 and not Pack.query.filter_by(source=source).first():
        db.session.add(Pack(user_id=user.id, reason="daily", note="Bustina del giorno", source=source))
        added = True
        room -= 1
    # espansioni in corso: in più una bustina speciale al giorno, con una sola carta dell'espansione
    for exp in active_expansions():
        for n in range(exp.packs_per_day if exp.packs_per_day is not None else 1):
            src = f"exp:{exp.id}:{user.id}:{today_rome()}" + (f":{n}" if n else "")
            if room > 0 and not Pack.query.filter_by(source=src).first():
                db.session.add(Pack(user_id=user.id, reason="exp", expansion_id=exp.id, source=src,
                                    note=f"Bustina speciale {exp.name}"))
                added = True
                room -= 1
    if added:
        db.session.commit()


def grant_for_wins(match):
    """A giornata chiusa: una bustina per ogni giocata vinta (singola o multipla). Mai due per la stessa."""
    label = f"vs {match.opponent.name}"
    sources = {p.source for p in Pack.query.filter(Pack.source.like("bet:%") | Pack.source.like("multi:%"))}
    option_ids = [o.id for o in match.options]
    created = []  # a chi è stata data una bustina adesso (una voce per bustina)
    for bet in Bet.query.filter(Bet.option_id.in_(option_ids), Bet.status == "won"):
        src = f"bet:{bet.id}"
        if src not in sources:
            db.session.add(Pack(user_id=bet.user_id, reason="win", source=src,
                                note=f"Giocata vinta {label}: {bet.option.label}"[:200]))
            created.append(bet.user_id)
    multis = {leg.multiple for leg in MultipleLeg.query.filter(MultipleLeg.option_id.in_(option_ids))}
    for m in multis:
        src = f"multi:{m.id}"
        if m.status == "won" and src not in sources:
            db.session.add(Pack(user_id=m.user_id, reason="win", source=src,
                                note=f"Multipla vinta da {len(m.legs)} scommesse"))
            created.append(m.user_id)
    return created


def grant_missing_win_packs(notify=True):
    """Controllo: una bustina per ogni giocata vinta (singola o multipla) di ogni giornata chiusa, anche dopo un ricalcolo
    del referto. Dà quelle che mancano (mai due per la stessa) e avvisa chi le riceve. {utente: quante}."""
    from collections import Counter
    from .models import Match
    given = Counter()
    for match in Match.query.filter(Match.status == "settled", Match.is_test.is_(False)):
        for uid in grant_for_wins(match):
            given[uid] += 1
    db.session.commit()
    if notify and given:
        from . import push
        for uid, n in given.items():
            push.send([uid], "🎁 Bustine che ti spettavano",
                      f"Hai {n} {'bustina' if n == 1 else 'bustine'} in più per giocate vinte: le trovi in Bustine.", "/bustine")
    return dict(given)


def collectable_players():
    return Player.query.filter(Player.active.is_(True)).order_by(Player.number, Player.name).all()


def pack_config():
    """Contenuto delle bustine normali della squadra: {"cards": N, "odds": [(bronzo, argento, oro, platino) per carta]}."""
    row = db.session.get(Setting, "pack_config")
    if row:
        try:
            data = json.loads(row.value)
            odds = [tuple(float(x) for x in o) for o in data["odds"]]
            if 1 <= len(odds) <= MAX_PACK_CARDS and all(len(o) == 4 for o in odds):
                return {"cards": len(odds), "odds": odds}
        except (ValueError, KeyError, TypeError):
            pass
    return {"cards": len(DEFAULT_SLOT_ODDS), "odds": [tuple(o) for o in DEFAULT_SLOT_ODDS]}


def set_pack_config(cards, odds):
    """Salva numero di carte e probabilità di ognuna (quattro numeri che fanno 100). `odds` vuoto: valori di base."""
    row = db.session.get(Setting, "pack_config") or Setting(key="pack_config", value="")
    if odds is None:
        if row.value:
            db.session.delete(row)
        db.session.commit()
        return pack_config()
    if not 1 <= cards <= MAX_PACK_CARDS:
        raise ValueError(f"Le carte per bustina vanno da 1 a {MAX_PACK_CARDS}")
    if len(odds) != cards:
        raise ValueError("Servono le probabilità di ogni carta")
    clean = []
    for n, o in enumerate(odds, 1):
        try:
            values = [float(x) for x in o]
        except (TypeError, ValueError):
            raise ValueError(f"Carta {n}: le probabilità devono essere numeri")
        if len(values) != 4 or any(v < 0 for v in values):
            raise ValueError(f"Carta {n}: servono quattro numeri (bronzo, argento, oro, platino) da 0 in su")
        if abs(sum(values) - 100) > 0.01:
            raise ValueError(f"Carta {n}: le quattro probabilità devono fare 100 (ora fanno {round(sum(values), 2)})")
        clean.append(values)
    row.value = json.dumps({"odds": clean})
    db.session.add(row)
    db.session.commit()
    return pack_config()


def rarity_chances():
    """Probabilità media di ogni rarità in una bustina (media delle carte)."""
    odds = pack_config()["odds"]
    return [sum(o[i] for o in odds) / len(odds) for i in range(len(RARITIES))]


def jersey_pct():
    """Probabilità (%) che una bustina normale contenga una maglia diamante: scelta dall'admin, di base circa 1 su 150."""
    row = db.session.get(Setting, "jersey_pct")
    try:
        return min(MAX_JERSEY_PCT, max(0.0, float(row.value))) if row and row.value != "" else JERSEY_DROP_PCT
    except ValueError:
        return JERSEY_DROP_PCT


def set_jersey_pct(pct):
    """Salva la probabilità della maglia diamante (da 0 a {MAX_JERSEY_PCT}%); vuoto torna al valore di base."""
    row = db.session.get(Setting, "jersey_pct") or Setting(key="jersey_pct", value="")
    if pct is None or pct == "":
        if row.value:
            db.session.delete(row)
        db.session.commit()
        return jersey_pct()
    try:
        value = float(pct)
    except (TypeError, ValueError):
        raise ValueError("La probabilità della maglia diamante deve essere un numero")
    if not 0 <= value <= MAX_JERSEY_PCT:
        raise ValueError(f"La probabilità della maglia diamante va da 0 a {MAX_JERSEY_PCT}%")
    row.value = str(value)
    db.session.add(row)
    db.session.commit()
    return jersey_pct()


def special_odds():
    """Cosa può uscire in più nelle bustine normali, con la probabilità: carte speciali e maglie diamante."""
    out = [{"name": e.name, "pct": e.drop_pct, "kind": "totw" if e.kind == "totw" else "edizione"} for e in drop_pool()]
    if jersey_images():
        out.append({"name": "Maglia diamante", "pct": round(jersey_pct(), 2), "kind": "diamante"})
    out += [{"name": c.title, "pct": round(c.pct, 2), "kind": "icon" if c.kind == "icon" else "extra"} for c in extra_cards()]
    return out


def draw_rarity(odds=None):
    weights = odds or [w for _, _, w in RARITIES]
    roll = _rng.uniform(0, sum(weights))
    for i, weight in enumerate(weights):
        roll -= weight
        if roll <= 0:
            return i
    return 0


def open_pack(pack):
    """Apre la bustina: una figurina per ogni posto (SLOT_ODDS), di giocatori diversi. Segna le nuove.
    Le bustine speciali di un'espansione hanno una sola carta di quell'espansione."""
    if pack.opened_at:
        raise ValueError("Bustina già aperta")
    if pack.expansion_id:
        return _open_expansion_pack(pack)
    players = collectable_players()
    if not players:
        raise ValueError("La rosa è vuota: non ci sono figurine da trovare")
    owned = {(s.player_id, s.rarity): s for s in UserSticker.query.filter_by(user_id=pack.user_id)}
    cards = []
    slots = pack_config()["odds"]
    picked = _rng.sample(players, min(len(players), len(slots)))
    for slot, odds in enumerate(slots[:len(picked)]):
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
    # a volte, in più, una carta speciale (Team of the Week o edizione in corso): al massimo una per bustina
    for exp in drop_pool():
        if _rng.uniform(0, 100) < exp.drop_pct:
            cards.append(_give_special(pack.user_id, exp, _rng.choice(exp.cards)))
            break
    # rarissima: la maglia diamante (solo se l'admin ha caricato la foto della maglia)
    images = jersey_images()
    if images and _rng.uniform(0, 100) < jersey_pct():
        cards.append(give_jersey(pack.user_id, _rng.choice(sorted(images)), images))
    # figurine extra dell'admin: ognuna con la sua probabilità, al massimo due per bustina
    got = icons = 0
    for card in extra_cards():
        if card.kind == "icon":  # le Icon: al massimo una per bustina, a parte dalle altre extra
            if icons < MAX_ICON_PER_PACK and _rng.uniform(0, 100) < card.pct:
                cards.append(give_extra(pack.user_id, card))
                icons += 1
        elif got < MAX_EXTRA_PER_PACK and _rng.uniform(0, 100) < card.pct:
            cards.append(give_extra(pack.user_id, card))
            got += 1
    pack.opened_at = utcnow()
    pack.contents_json = json.dumps(cards)
    return cards


EXCHANGE_COST = 10  # doppioni della stessa rarità per sbloccare una figurina nuova di quella rarità


def _exchange_state(user_id, players):
    """Per ogni rarità: doppioni (copie oltre la prima) e figurine ancora da trovare."""
    ids = {p.id for p in players}
    rows = [s for s in UserSticker.query.filter_by(user_id=user_id) if s.player_id in ids]
    out = []
    for r in range(len(RARITIES)):
        have = {s.player_id for s in rows if s.rarity == r and s.count > 0}
        out.append({"rarity": r, "dupes": sum(max(0, s.count - 1) for s in rows if s.rarity == r),
                    "missing": len(ids - have)})
    return out


def exchange(user, rarity):
    """Scambia EXCHANGE_COST doppioni di una rarità con una figurina di quella rarità che manca (a caso).
    Si tolgono prima le copie dei giocatori con più doppioni; di ognuno resta sempre almeno una copia."""
    if rarity not in range(len(RARITIES)):
        raise ValueError("Rarità non valida")
    players = collectable_players()
    state = _exchange_state(user.id, players)[rarity]
    label = RARITIES[rarity][1].lower()
    if state["missing"] == 0:
        raise ValueError(f"Hai già tutte le figurine {label}: niente da sbloccare")
    if state["dupes"] < EXCHANGE_COST:
        raise ValueError(f"Servono {EXCHANGE_COST} doppioni {label}: ne hai {state['dupes']}")
    ids = {p.id for p in players}
    rows = [s for s in UserSticker.query.filter_by(user_id=user.id, rarity=rarity) if s.player_id in ids]
    to_spend = EXCHANGE_COST
    while to_spend:
        top = max((s for s in rows if s.count > 1), key=lambda s: s.count)
        top.count -= 1
        to_spend -= 1
    have = {s.player_id for s in rows if s.count > 0}
    player = _rng.choice([p for p in players if p.id not in have])
    row = next((s for s in rows if s.player_id == player.id), None)
    if row:
        row.count = 1
    else:
        db.session.add(UserSticker(user_id=user.id, player_id=player.id, rarity=rarity, count=1))
    card = {"player_id": player.id, "rarity": rarity, "new": True}
    # traccia dello scambio (per l'obiettivo e lo storico): come una bustina già aperta, che però non conta tra le bustine
    db.session.add(Pack(user_id=user.id, reason="swap", note=f"Scambio di {EXCHANGE_COST} doppioni {label}",
                        opened_at=utcnow(), contents_json=json.dumps([card])))
    return card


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
        "rarities": [{"key": k, "label": label, "chance": c} for (k, label, _), c in zip(RARITIES, rarity_chances())],
        "owned": owned,
        "distinct": distinct,
        "total": total,
        "packs": [p.to_dict() for p in packs],
        "pack_size": pack_config()["cards"],
        "pending_cap": MAX_PENDING_PACKS,
        "slot_odds": pack_config()["odds"],
        "special_odds": special_odds(),
        "next_daily_at": next_daily_at(),
        "expansions": expansions_for(user),
        "totw": totw_binder(user),
        "jerseys": jerseys_of(user.id),
        "extras": extras_of(user),
        "exchange": _exchange_state(user.id, players),
        "wishes": wishes_of(user.id),
        "card_wishes": card_wishes_of(user.id),
        "exchange_cost": EXCHANGE_COST,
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
    opened = dict(db.session.query(Pack.user_id, db.func.count())
                  .filter(Pack.opened_at.isnot(None), Pack.reason != "swap").group_by(Pack.user_id))
    swaps = dict(db.session.query(Pack.user_id, db.func.count()).filter(Pack.reason == "swap").group_by(Pack.user_id))
    for uid in set(by_user) | set(opened) | set(swaps):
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
            "stk_swaps": swaps.get(uid, 0),
        }
    for uid, n in db.session.query(UserJersey.user_id, db.func.count()).filter(UserJersey.count > 0).group_by(
            UserJersey.user_id):
        out.setdefault(uid, {})["stk_jersey"] = n
    return out


# ---------- figurine extra ----------

MAX_EXTRAS = 12  # figurine extra per squadra
MAX_ICONS = 12  # carte Icon per squadra
MAX_ICON_PER_PACK = 1
MAX_EXTRA_PER_PACK = 2


def extra_cards():
    """Le figurine extra attive e con l'immagine (le altre non escono ancora)."""
    return ExtraCard.query.filter(ExtraCard.active.is_(True),
                                  ExtraCard.image.isnot(None), ExtraCard.pct > 0).order_by(ExtraCard.id).all()


def extra_card(card, new=False):
    icon = card.kind == "icon"
    return {"extra": card.id, "kind": card.kind, "player_id": None if icon else card.player_id, "rarity": 3, "new": new,
            "special": {"theme": "icon" if icon else "diamante", "name": "ICON" if icon else (card.label or "Extra"),
                        "title": card.title, "image_url": f"/media/{card.image}" if card.image else None}}


def give_extra(user_id, card):
    row = UserExtraCard.query.filter_by(user_id=user_id, card_id=card.id).first()
    new = row is None
    if new:
        row = UserExtraCard(user_id=user_id, card_id=card.id, count=0)
        db.session.add(row)
    row.count += 1
    return extra_card(card, new)


def extras_of(user):
    """Le figurine extra nell'album: trovata o no, e quante copie."""
    owned = {e.card_id: e.count for e in UserExtraCard.query.filter_by(user_id=user.id)}
    return [{**extra_card(c), "id": c.id, "count": owned.get(c.id, 0)} for c in extra_cards()]


FULL_ART = "-full"  # nel nome del file: l'immagine riempie tutta la carta (la carta la mostra a tutta pagina)


def prepare_card_image(image):
    """Immagine di una carta speciale (720x960). Restituisce (immagine, a tutta pagina).
    - sfondo verde o a tinta unita: tolto, il soggetto ritagliato e messo al centro;
    - già trasparente: ritagliata e messa al centro;
    - illustrazione piena con il suo sfondo (per esempio un'immagine quadrata): riempie la carta, con lo sfondo
      sfocato preso dall'immagine stessa e l'immagine intera, nitida, davanti (sopra la fascia del nome)."""
    from PIL import ImageFilter
    cut, how = remove_background(image)
    size = (720, 960)
    if not how and cut.getchannel("A").getextrema()[0] >= 250:
        src = image.convert("RGB")
        canvas = ImageOps.fit(src, size, Image.LANCZOS).filter(ImageFilter.GaussianBlur(28)).convert("RGBA")
        free = int(size[1] * 0.80)  # la fascia del nome copre il fondo: l'immagine sta nello spazio sopra
        fg = ImageOps.contain(src, (size[0], free), Image.LANCZOS).convert("RGBA")
        canvas.alpha_composite(fg, ((size[0] - fg.width) // 2, (free - fg.height) // 2 + int(size[1] * 0.015)))
        return canvas, True
    box = cut.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
    if box:
        cut = cut.crop(box)
    inner = ImageOps.contain(cut, (int(size[0] * 0.92), int(size[1] * 0.92)), Image.LANCZOS)
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    img.alpha_composite(inner, ((size[0] - inner.width) // 2, (size[1] - inner.height) // 2))
    return img, False


def prepare_icon_image(image):
    """Avatar di una carta Icon (720x960): sfondo tolto, soggetto grande in basso, in bianco e nero (con un velo
    caldo appena percettibile, come le foto d'epoca). Se lo sfondo non si può togliere (foto piena) la foto intera
    in bianco e nero riempie la carta. Restituisce (immagine, a tutta pagina)."""
    from PIL import ImageEnhance
    cut, how = remove_background(image)
    size = (720, 960)
    if not how and cut.getchannel("A").getextrema()[0] >= 250:
        base, full = prepare_card_image(image)[0], True
    else:
        box = cut.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
        if box:
            cut = cut.crop(box)
        subject = ImageOps.contain(cut, (size[0], int(size[1] * 0.92)), Image.LANCZOS)
        base = Image.new("RGBA", size, (0, 0, 0, 0))
        base.alpha_composite(subject, ((size[0] - subject.width) // 2, int(size[1] * 0.96) - subject.height))
        full = False
    alpha = base.getchannel("A")
    gray = ImageOps.autocontrast(ImageOps.grayscale(base.convert("RGB")), cutoff=1)
    gray = ImageEnhance.Contrast(gray).enhance(1.15)
    tone = ImageOps.colorize(gray, black="#14110c", mid="#9d9484", white="#fbf8ee").convert("RGBA")
    tone.putalpha(alpha)
    return tone, full


def save_extra_image(card, image):
    img, full = prepare_icon_image(image) if card.kind == "icon" else prepare_card_image(image)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    name = f"extras/{card.id}-{hashlib.sha1(buf.getvalue()).hexdigest()[:12]}{FULL_ART if full else ''}.png"
    (upload_dir() / "extras").mkdir(parents=True, exist_ok=True)
    (upload_dir() / name).write_bytes(buf.getvalue())
    card.image = name


# ---------- maglia diamante ----------

def jersey_images():
    """{"home": file, "away": file} delle maglie caricate dall'admin."""
    rows = Setting.query.filter(Setting.key.in_([f"jersey_{k}" for k in JERSEYS]))
    return {r.key.removeprefix("jersey_"): r.value for r in rows if r.value}


def jersey_card(kind, new, images):
    return {"jersey": kind, "player_id": None, "rarity": 3, "new": new,
            "special": {"theme": "diamante", "name": "Maglia da gioco", "title": JERSEYS[kind],
                        "image_url": f"/media/{images[kind]}" if images.get(kind) else None}}


def give_jersey(user_id, kind, images):
    row = UserJersey.query.filter_by(user_id=user_id, kind=kind).first()
    new = row is None
    if new:
        row = UserJersey(user_id=user_id, kind=kind, count=0)
        db.session.add(row)
    row.count += 1
    return jersey_card(kind, new, images)


def jerseys_of(user_id):
    """Le due maglie nell'album (solo quelle che l'admin ha caricato): trovata o no, e quante copie."""
    images = jersey_images()
    owned = {j.kind: j.count for j in UserJersey.query.filter_by(user_id=user_id)}
    return [{**jersey_card(k, False, images), "count": owned.get(k, 0)} for k in JERSEYS if k in images]


def save_jersey(kind, image, raw):
    """Foto della maglia: sfondo verde o a tinta unita tolto (come gli avatar pronti), maglia ritagliata e messa al
    centro, salvata con l'impronta nel nome (niente cache vecchia)."""
    if kind not in JERSEYS:
        raise ValueError("Maglia non valida")
    img, full = prepare_card_image(image)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    name = f"jerseys/{kind}-{hashlib.sha1(buf.getvalue()).hexdigest()[:12]}{FULL_ART if full else ''}.png"
    folder = upload_dir() / "jerseys"
    folder.mkdir(parents=True, exist_ok=True)
    (upload_dir() / name).write_bytes(buf.getvalue())
    row = db.session.get(Setting, f"jersey_{kind}") or Setting(key=f"jersey_{kind}")
    row.value = name
    db.session.add(row)


# ---------- scambi tra compagni ----------

MAX_PENDING_TRADES = 5  # proposte in attesa per utente: niente valanghe


def _row(user_id, player_id, rarity):
    return UserSticker.query.filter_by(user_id=user_id, player_id=player_id, rarity=rarity).first()


def _dupes_of(user_id, rarity, players):
    ids = {p.id for p in players}
    return [s.player_id for s in UserSticker.query.filter_by(user_id=user_id, rarity=rarity)
            if s.count >= 2 and s.player_id in ids]


MAX_WISHES = 12  # figurine cercate per utente


def wishes_of(user_id):
    return [{"player_id": w.player_id, "rarity": w.rarity} for w in Wish.query.filter_by(user_id=user_id).order_by(Wish.id)]


def toggle_wish(user, player_id, rarity):
    """Cuore sulla figurina che cerchi (di nuovo per toglierlo). Solo figurine che ancora non hai."""
    if rarity not in range(len(RARITIES)) or player_id not in {p.id for p in collectable_players()}:
        raise ValueError("Figurina non valida")
    row = Wish.query.filter_by(user_id=user.id, player_id=player_id, rarity=rarity).first()
    if row:
        db.session.delete(row)
        return False
    if _row(user.id, player_id, rarity) and _row(user.id, player_id, rarity).count > 0:
        raise ValueError("Questa figurina ce l'hai già")
    if Wish.query.filter_by(user_id=user.id).count() >= MAX_WISHES:
        raise ValueError(f"Puoi cercarne al massimo {MAX_WISHES}: togline una")
    db.session.add(Wish(user_id=user.id, player_id=player_id, rarity=rarity))
    return True


def market(user, rarity):
    """Per proporre uno scambio di una rarità: i miei doppioni, i miei mancanti e i doppioni dei compagni.
    Di ogni compagno anche cosa cerca (il cuore) e quali dei miei doppioni gli servono."""
    players = collectable_players()
    mine = set(_dupes_of(user.id, rarity, players))
    have = {s.player_id for s in UserSticker.query.filter_by(user_id=user.id, rarity=rarity) if s.count > 0}
    wanted, wanted_all = {}, {}
    for w in Wish.query.all():
        wanted_all.setdefault(w.user_id, []).append({"player_id": w.player_id, "rarity": w.rarity})
        if w.rarity == rarity:
            wanted.setdefault(w.user_id, set()).add(w.player_id)
    others = []
    for u in User.query.filter(User.id != user.id).order_by(User.name):
        dupes = _dupes_of(u.id, rarity, players)
        wants = sorted(wanted.get(u.id, set()))
        if dupes or (set(wants) & mine) or wanted_all.get(u.id):
            their = {s.player_id for s in UserSticker.query.filter_by(user_id=u.id, rarity=rarity) if s.count > 0}
            others.append({"user_id": publicid.of(u.id), "name": u.name, "dupes": dupes, "has": sorted(their),
                           "useful": [pid for pid in dupes if pid not in have],
                           # i miei doppioni che a lui mancano: scambio utile anche per lui
                           "useful_for_them": [pid for pid in sorted(mine) if pid not in their],
                           "wants": wants, "wants_from_me": [pid for pid in wants if pid in mine],
                           # tutta la sua lista dei desideri (ogni rarità)
                           "wishes_all": wanted_all.get(u.id, [])})
    others.sort(key=lambda o: (-len(o["useful"]) - len(o["wants_from_me"]), o["name"].lower()))
    wanted_by = {}  # quali dei miei doppioni cercano i compagni
    for o in others:
        for pid in o["wants_from_me"]:
            wanted_by.setdefault(pid, []).append(o["name"])
    return {"rarity": rarity, "my_dupes": sorted(mine), "missing": sorted({p.id for p in players} - have),
            "others": others, "wanted_by": {str(k): v for k, v in wanted_by.items()}}


def _mate_id(user, handle):
    """Il compagno scelto in uno scambio: arriva come codice pubblico, qui diventa l'id vero (0 se non esiste)."""
    ids = [i for (i,) in db.session.query(User.id)]
    return publicid.resolve(handle, ids) or 0


def propose_trade(user, to_user_id, rarity, give, want):
    if rarity not in range(len(RARITIES)):
        raise ValueError("Rarità non valida")
    other = db.session.get(User, _mate_id(user, to_user_id))
    if not other or other.id == user.id:
        raise ValueError("Scegli un compagno")
    players = {p.id for p in collectable_players()}
    give, want = int(give or 0), int(want or 0)
    if give not in players or want not in players:
        raise ValueError("Figurina non valida")
    if give == want:
        raise ValueError("Scegli due giocatori diversi")
    mine, theirs = _row(user.id, give, rarity), _row(other.id, want, rarity)
    if not mine or mine.count < 2:
        raise ValueError("Puoi offrire solo un tuo doppione")
    if not theirs or theirs.count < 2:
        raise ValueError(f"{other.name} non ha più quel doppione")
    pending = Trade.query.filter_by(from_user_id=user.id, status="pending")
    if pending.count() >= MAX_PENDING_TRADES:
        raise ValueError(f"Hai già {MAX_PENDING_TRADES} proposte in attesa: aspetta una risposta o ritirane una")
    if pending.filter_by(to_user_id=other.id, give_player_id=give, want_player_id=want, rarity=rarity).first():
        raise ValueError("Questa proposta l'hai già fatta")
    trade = Trade(from_user_id=user.id, to_user_id=other.id, rarity=rarity, give_player_id=give, want_player_id=want)
    db.session.add(trade)
    return trade


def _move(from_id, to_id, player_id, rarity):
    src = _row(from_id, player_id, rarity)
    src.count -= 1
    dst = _row(to_id, player_id, rarity)
    if dst:
        dst.count += 1
    else:
        db.session.add(UserSticker(user_id=to_id, player_id=player_id, rarity=rarity, count=1))


def answer_trade(user, trade_id, accept):
    """Chi riceve accetta o rifiuta; chi propone può ritirare (accept=None). Si scambia solo se entrambi hanno
    ancora il loro doppione, altrimenti la proposta decade."""
    trade = db.session.get(Trade, int(trade_id or 0))
    if not trade or user.id not in (trade.from_user_id, trade.to_user_id):
        raise ValueError("Scambio inesistente")
    if trade.status != "pending":
        raise ValueError("Questo scambio è già chiuso")
    trade.decided_at = utcnow()
    if accept is None:
        if user.id != trade.from_user_id:
            raise ValueError("Solo chi l'ha proposto può ritirarlo")
        trade.status = "cancelled"
        return trade
    if user.id != trade.to_user_id:
        raise ValueError("Solo chi la riceve può rispondere")
    if not accept:
        trade.status = "declined"
        return trade
    # si chiude con un'unica UPDATE condizionata: due "accetta" insieme non scambiano due volte
    if not Trade.query.filter(Trade.id == trade.id, Trade.status == "pending").update(
            {Trade.status: "accepted"}, synchronize_session=False):
        raise ValueError("Questo scambio è già chiuso")
    if trade.kind == "totw":
        give = _crow(trade.from_user_id, trade.give_card_id)
        want = _crow(trade.to_user_id, trade.want_card_id)
    else:
        give = _row(trade.from_user_id, trade.give_player_id, trade.rarity)
        want = _row(trade.to_user_id, trade.want_player_id, trade.rarity)
    if not give or give.count < 2 or not want or want.count < 2:
        trade.status = "cancelled"
        db.session.commit()
        raise ValueError("Uno dei due doppioni non c'è più: lo scambio è decaduto")
    if trade.kind == "totw":
        _move_card(trade.from_user_id, trade.to_user_id, trade.give_card_id)
        _move_card(trade.to_user_id, trade.from_user_id, trade.want_card_id)
    else:
        _move(trade.from_user_id, trade.to_user_id, trade.give_player_id, trade.rarity)
        _move(trade.to_user_id, trade.from_user_id, trade.want_player_id, trade.rarity)
    trade.status = "accepted"
    return trade


def trade_dict(t, names, cards=None, me=None):
    """cards: {id carta: ExpansionCard} per gli scambi del Team of the Week; me: chi guarda (per «ce l'hai già»)."""
    def side(player_id, card_id):
        if t.kind == "totw" and card_id in (cards or {}):
            info = totw_card_info(cards[card_id])
            have = bool(me and (_crow(me, card_id) or UserExpansionCard(count=0)).count > 0)
            return {"id": card_id, "name": f"{names.get(info['player_id'], '?')} ★{info['nth']}", "player_id": info["player_id"],
                    "special": info, "have": have}
        return {"id": player_id, "name": names.get(player_id, "?"), "player_id": player_id, "special": None}
    return {"id": t.id, "kind": t.kind, "from": {"name": t.from_user.name},
            "to": {"name": t.to_user.name}, "rarity": t.rarity,
            "give": side(t.give_player_id, t.give_card_id), "want": side(t.want_player_id, t.want_card_id),
            "status": t.status, "created_at": t.created_at.isoformat() + "Z"}


def trades_of(user):
    names = {p.id: p.name for p in Player.query}
    q = Trade.query.filter((Trade.from_user_id == user.id) | (Trade.to_user_id == user.id)).order_by(Trade.id.desc())
    rows = q.limit(40).all()
    ids = {x for t in rows for x in (t.give_card_id, t.want_card_id) if x}
    cards = {c.id: c for c in ExpansionCard.query.filter(ExpansionCard.id.in_(ids or [0]))}
    d = lambda t: trade_dict(t, names, cards, user.id)
    return {"incoming": [d(t) for t in rows if t.to_user_id == user.id and t.status == "pending"],
            "outgoing": [d(t) for t in rows if t.from_user_id == user.id and t.status == "pending"],
            "history": [d(t) for t in rows if t.status != "pending"][:15]}


# ---------- scambi del Team of the Week ----------
# Una carta del Team of the Week si scambia con un'altra carta del Team of the Week: un tuo doppione per un doppione
# di un compagno, come per le figurine normali. Carte di settimane e giocatori diversi vanno bene.

def _crow(user_id, card_id):
    return UserExpansionCard.query.filter_by(user_id=user_id, card_id=card_id).first()


def _totw_cards():
    exps = Expansion.query.filter(Expansion.kind == "totw", Expansion.confirmed_at.isnot(None)).all()
    return {c.id: c for e in exps for c in e.cards}


def card_wishes_of(user_id):
    """Le carte del Team of the Week che l'utente cerca e ancora non ha."""
    have = {r.card_id for r in UserExpansionCard.query.filter_by(user_id=user_id) if r.count > 0}
    return [w.card_id for w in WishCard.query.filter_by(user_id=user_id).order_by(WishCard.id) if w.card_id not in have]


def toggle_card_wish(user, card_id):
    """Cuore su una carta del Team of the Week che cerchi (di nuovo per toglierlo). Solo carte che ancora non hai."""
    if card_id not in _totw_cards():
        raise ValueError("Carta non valida")
    row = WishCard.query.filter_by(user_id=user.id, card_id=card_id).first()
    if row:
        db.session.delete(row)
        return False
    mine = _crow(user.id, card_id)
    if mine and mine.count > 0:
        raise ValueError("Questa carta ce l'hai già")
    if Wish.query.filter_by(user_id=user.id).count() + WishCard.query.filter_by(user_id=user.id).count() >= MAX_WISHES:
        raise ValueError(f"Puoi cercarne al massimo {MAX_WISHES}: togline una")
    db.session.add(WishCard(user_id=user.id, card_id=card_id))
    return True


def totw_card_info(card):
    e = card.expansion
    m = e.match
    return {"id": card.id, "theme": "totw", "player_id": card.player_id, "title": card.title, "name": e.name,
            "image_url": f"/media/{card.image}" if card.image else None, "nth": card.nth or 1,
            "match": f"vs {m.opponent.name}" if m else e.name}


def totw_market(user):
    """Per proporre uno scambio del Team of the Week: i miei doppioni, i mancanti e i doppioni dei compagni, con
    quello che cercano (il cuore) e quali dei miei doppioni gli servono."""
    cards = _totw_cards()
    owned = {}
    for r in UserExpansionCard.query.filter(UserExpansionCard.card_id.in_(list(cards) or [0])):
        owned.setdefault(r.user_id, {})[r.card_id] = r.count
    wishes = {}
    for w in WishCard.query.filter(WishCard.card_id.in_(list(cards) or [0])):
        if owned.get(w.user_id, {}).get(w.card_id, 0) == 0:
            wishes.setdefault(w.user_id, []).append(w.card_id)
    mine = owned.get(user.id, {})
    my_dupes = sorted(c for c, n in mine.items() if n >= 2)
    others = []
    for u in User.query.filter(User.id != user.id).order_by(User.name):
        theirs = owned.get(u.id, {})
        dupes = sorted(c for c, n in theirs.items() if n >= 2)
        wants = wishes.get(u.id, [])
        if dupes or wants:
            others.append({"user_id": publicid.of(u.id), "name": u.name, "dupes": dupes, "has": sorted(c for c, n in theirs.items() if n > 0),
                           "useful": [c for c in dupes if mine.get(c, 0) == 0],
                           "useful_for_them": [c for c in my_dupes if theirs.get(c, 0) == 0],
                           "wishes": wants, "wants_from_me": [c for c in wants if c in my_dupes]})
    others.sort(key=lambda o: (-len(o["useful"]) - len(o["wants_from_me"]), o["name"].lower()))
    wanted_by = {}  # quali dei miei doppioni cercano i compagni
    for o in others:
        for c in o["wants_from_me"]:
            wanted_by.setdefault(str(c), []).append(o["name"])
    return {"kind": "totw", "cards": {str(c.id): totw_card_info(c) for c in cards.values()},
            "my_dupes": my_dupes, "my_counts": {str(c): n for c, n in mine.items()},
            "my_wishes": card_wishes_of(user.id), "wanted_by": wanted_by,
            "missing": sorted(c for c in cards if mine.get(c, 0) == 0), "others": others}


def _move_card(from_id, to_id, card_id):
    src = _crow(from_id, card_id)
    src.count -= 1
    dst = _crow(to_id, card_id)
    if dst:
        dst.count += 1
    else:
        db.session.add(UserExpansionCard(user_id=to_id, card_id=card_id, count=1))


def propose_totw_trade(user, to_user_id, give, want):
    other = db.session.get(User, _mate_id(user, to_user_id))
    if not other or other.id == user.id:
        raise ValueError("Scegli un compagno")
    cards = _totw_cards()
    give, want = int(give or 0), int(want or 0)
    if give not in cards or want not in cards:
        raise ValueError("Carta non valida")
    if give == want:
        raise ValueError("Scegli due carte diverse")
    mine, theirs = _crow(user.id, give), _crow(other.id, want)
    if not mine or mine.count < 2:
        raise ValueError("Puoi offrire solo un tuo doppione")
    if not theirs or theirs.count < 2:
        raise ValueError(f"{other.name} non ha più quel doppione")
    pending = Trade.query.filter_by(from_user_id=user.id, status="pending")
    if pending.count() >= MAX_PENDING_TRADES:
        raise ValueError(f"Hai già {MAX_PENDING_TRADES} proposte in attesa: aspetta una risposta o ritirane una")
    if pending.filter_by(to_user_id=other.id, kind="totw", give_card_id=give, want_card_id=want).first():
        raise ValueError("Questa proposta l'hai già fatta")
    trade = Trade(from_user_id=user.id, to_user_id=other.id, rarity=3, kind="totw", give_card_id=give, want_card_id=want,
                  give_player_id=cards[give].player_id, want_player_id=cards[want].player_id)
    db.session.add(trade)
    return trade


# ---------- bonus sulle scommesse ----------
# chi ha la figurina di un giocatore gioca le scommesse su di lui con la quota maggiorata (conta la più rara).
# Le carte speciali (espansioni, Team of the Week) danno +5 punti percentuali in più della figurina normale più rara
# che hai di quel giocatore (senza figurine normali, come se avessi il bronzo).
BOOST_PCT = [5, 10, 15, 25]  # bronzo, argento, oro, platino
SPECIAL_EXTRA_PCT = 5


def boost_levels(user_id):
    """{giocatore: (rarità, percentuale di bonus, c'è una carta speciale)} per l'utente."""
    base, special = {}, set()
    for s in UserSticker.query.filter(UserSticker.user_id == user_id, UserSticker.count > 0):
        base[s.player_id] = max(base.get(s.player_id, -1), s.rarity)
    for (pid,) in db.session.query(ExpansionCard.player_id).join(
            UserExpansionCard, UserExpansionCard.card_id == ExpansionCard.id).filter(
            UserExpansionCard.user_id == user_id, UserExpansionCard.count > 0):
        special.add(pid)
    # le versioni speciali fisse di un giocatore (figurine extra con il giocatore) valgono come carte speciali
    for (pid,) in db.session.query(ExtraCard.player_id).join(
            UserExtraCard, UserExtraCard.card_id == ExtraCard.id).filter(
            UserExtraCard.user_id == user_id, UserExtraCard.count > 0, ExtraCard.player_id.isnot(None)):
        special.add(pid)
    out = {}
    for pid in set(base) | special:
        rarity = max(base.get(pid, -1), 0 if pid in special else -1)
        pct = BOOST_PCT[rarity] + (SPECIAL_EXTRA_PCT if pid in special else 0)
        out[pid] = (rarity, pct, pid in special)
    return out


def boosted(odds, pct):
    return round(odds * (1 + pct / 100), 2)


def bet_player_id(option):
    """Il giocatore su cui è una scommessa. Quelle sul coach (cambi, timeout) non hanno il giocatore segnato
    perché sono di squadra: valgono per l'allenatore in rosa."""
    if option.player_id:
        return option.player_id
    if option.template.startswith("coach_"):
        coach = Player.query.filter_by(role="A", active=True).order_by(Player.id).first()
        return coach.id if coach else None
    return None


def boost_for(user_id, option, levels=None):
    """(rarità, % di bonus, quota maggiorata, speciale) se l'utente ha una figurina del giocatore della scommessa,
    altrimenti (None, 0, quota, False)."""
    from . import features
    pid = bet_player_id(option)
    if not pid or not features.on("stickers"):
        return None, 0, option.odds, False
    levels = boost_levels(user_id) if levels is None else levels
    if pid not in levels:
        return None, 0, option.odds, False
    rarity, pct, special = levels[pid]
    return rarity, pct, boosted(option.odds, pct), special


def refresh_bets(user_id):
    """Una figurina nuova può maggiorare le giocate già fatte, finché la partita non è iniziata: le quote si
    aggiornano (singole e multiple) e chi le ha giocate riceve una notifica."""
    from . import push
    from .models import Bet, Multiple
    levels = boost_levels(user_id)
    changed = []
    for bet in Bet.query.filter_by(user_id=user_id, status="pending"):
        if not bet.option.match.accepting_bets:
            continue
        rarity, pct, odds, _ = boost_for(user_id, bet.option, levels)
        if odds != bet.odds or bet.boost != rarity:
            changed.append((bet.option.label, bet.odds, odds))
            bet.boost, bet.boost_pct, bet.odds = rarity, pct, odds
    for m in Multiple.query.filter_by(user_id=user_id, status="pending"):
        if not all(leg.option.match.accepting_bets for leg in m.legs):
            continue
        new = [boost_for(user_id, leg.option, levels)[2] for leg in m.legs]
        total = round(min(_product(new), current_app.config["MULTIPLE_MAX_ODDS"]), 2)
        if total != m.odds:
            changed.append((f"Multipla da {len(m.legs)} scommesse", m.odds, total))
            for leg, odds in zip(m.legs, new):
                leg.odds = odds
            m.odds = total
    if changed:
        db.session.commit()
        label, old, new = changed[0]
        more = f" (e altre {len(changed) - 1})" if len(changed) > 1 else ""
        push.send([user_id], "🃏 La tua figurina alza le quote",
                  f"{label}: da {old:.2f} a {new:.2f}{more}".replace(".", ","), "/scommesse")
    return len(changed)


def _product(values):
    out = 1.0
    for v in values:
        out *= v
    return out


# ---------- espansioni a tempo limitato ----------

THEMES = {"speciale": "Speciale", "natale": "Natale", "carnevale": "Carnevale", "pasqua": "Pasqua",
          "tots": "Team of the Season", "totw": "Team of the Week", "halloween": "Halloween", "estate": "Estate", "playoff": "Playoff"}


def _today():
    return datetime.now(ROME).date()


def active_expansions():
    today = _today()
    return [e for e in Expansion.query.filter(Expansion.active.is_(True), Expansion.kind == "limited",
                                              Expansion.starts_on <= today, Expansion.ends_on >= today) if e.cards]


def _special(exp, card):
    return {"card_id": card.id, "expansion_id": exp.id, "theme": exp.theme, "name": exp.name, "title": card.title,
            "image_url": f"/media/{card.image}" if card.image else None, "nth": card.nth}


def _give_special(user_id, exp, card):
    row = UserExpansionCard.query.filter_by(user_id=user_id, card_id=card.id).first()
    new = row is None
    if new:
        row = UserExpansionCard(user_id=user_id, card_id=card.id, count=0)
        db.session.add(row)
    row.count += 1
    return {"player_id": card.player_id, "rarity": 3, "new": new, "special": _special(exp, card)}


# ---------- Team of the Week ----------

TOTW_SIZE = 2  # quanti giocatori nel Team of the Week
TOTW_DROP_PCT = 30  # % di trovarne una nelle bustine normali


def player_rating(st):
    """Voto della partita dal referto: punti fatti, meno gli errori, più ricezioni e difese buone."""
    extra = json.loads(st.extra_json) if st.extra_json else {}
    score = st.points - (st.attack_errors or 0) - 0.5 * (st.serve_errors or 0) - 0.5 * (st.blocked or 0) \
        - 0.5 * (st.other_errors or 0)
    score += 0.5 * (extra.get("rec_pp", 0) + extra.get("def_pp", 0)) + 0.25 * (extra.get("rec_p", 0) + extra.get("def_p", 0))
    score -= extra.get("rec_err", 0) + 0.5 * extra.get("def_err", 0)
    if st.red_card:
        score -= 3
    return round(score, 2)


def rating_why(st):
    parts = [f"{st.points} punti"]
    if st.aces:
        parts.append(f"{st.aces} ace")
    if st.blocks:
        parts.append(f"{st.blocks} muri")
    extra = json.loads(st.extra_json) if st.extra_json else {}
    good = extra.get("rec_pp", 0) + extra.get("rec_p", 0) + extra.get("def_pp", 0) + extra.get("def_p", 0)
    if good:
        parts.append(f"{good} ricezioni/difese buone")
    # errori veri: le murate prese non sono errori (restano a parte, nel voto)
    errors = (st.attack_errors or 0) + (st.serve_errors or 0) + (st.other_errors or 0) + extra.get("rec_err", 0)
    parts.append(f"{errors} errori")
    return ", ".join(parts)


def totw_candidates(match, n=TOTW_SIZE):
    """I migliori della partita secondo il voto, solo tra chi ha giocato e si può collezionare."""
    ids = {p.id for p in collectable_players()}
    rows = [s for s in match.stats if s.played and s.player_id in ids and s.player.role != "A"]
    rows.sort(key=lambda s: (-player_rating(s), -s.points, s.player_id))
    return rows[:n]


def propose_totw(match):
    """Bozza del Team of the Week a giornata chiusa: i 2 migliori dal referto. L'admin la conferma (o cambia i
    giocatori) prima che si trovi nelle bustine. Una bozza non ancora confermata si ricalcola se cambia il referto."""
    exp = Expansion.query.filter_by(kind="totw", match_id=match.id).first()
    if exp and exp.confirmed_at:
        return exp
    best = totw_candidates(match)
    if not best:
        return exp
    if not exp:
        day = _today()
        exp = Expansion(kind="totw", match_id=match.id, theme="totw", active=False, starts_on=day, ends_on=day,
                        packs_per_day=0, cards_per_pack=1, drop_pct=TOTW_DROP_PCT, name=f"Team of the Week vs {match.opponent.name}"[:60])
        db.session.add(exp)
    exp.cards = [ExpansionCard(player_id=s.player_id, title="") for s in best]
    return exp


def set_totw(match, player_ids):
    """Team of the Week scelto a mano dall'admin: sempre 2 giocatori della squadra."""
    ids = list(dict.fromkeys(int(x) for x in player_ids))
    players = Player.query.filter(Player.id.in_(ids)).all() if ids else []
    if len(players) != len(ids) or len(ids) != TOTW_SIZE:
        raise ValueError(f"Il Team of the Week ha sempre {TOTW_SIZE} giocatori: scegline {TOTW_SIZE} della squadra")
    exp = Expansion.query.filter_by(kind="totw", match_id=match.id).first()
    if exp and exp.confirmed_at:
        raise ValueError("Questo Team of the Week è già confermato")
    if not exp:
        day = _today()
        exp = Expansion(kind="totw", match_id=match.id, theme="totw", active=False, starts_on=day, ends_on=day,
                        packs_per_day=0, cards_per_pack=1, drop_pct=TOTW_DROP_PCT,
                        name=f"Team of the Week vs {match.opponent.name}"[:60])
        db.session.add(exp)
    exp.cards = [ExpansionCard(player_id=pid, title="") for pid in ids]
    return exp


def publish_totw(exp):
    """L'admin conferma: da ora il Team of the Week si trova nelle bustine. Ogni carta segna la volta numero
    quanto per quel giocatore (contando i Team of the Week già pubblicati)."""
    if exp.kind != "totw":
        raise ValueError("Non è un Team of the Week")
    if len(exp.cards) != TOTW_SIZE:
        raise ValueError(f"Il Team of the Week ha sempre {TOTW_SIZE} giocatori: ora ne ha {len(exp.cards)}")
    if not exp.confirmed_at:
        for card in exp.cards:
            card.nth = 1 + db.session.query(ExpansionCard.id).join(Expansion).filter(
                Expansion.kind == "totw", Expansion.confirmed_at.isnot(None),
                ExpansionCard.player_id == card.player_id).count()
        exp.confirmed_at = utcnow()
    exp.active = True


def next_match_after(match):
    from .models import Match
    return Match.query.filter(Match.id != match.id, Match.is_test.is_(False), Match.starts_at > match.starts_at,
                              Match.status != "cancelled").order_by(Match.starts_at).first()


def totw_open(exp, now=None):
    """Il Team of the Week si trova nelle bustine dalla conferma fino all'inizio della partita dopo.
    L'admin può forzarlo aperto o chiuso."""
    if not exp.active or not exp.confirmed_at or not exp.cards:
        return False
    if exp.force in ("open", "closed"):
        return exp.force == "open"
    nxt = next_match_after(exp.match) if exp.match else None
    if not nxt:
        return True
    return (now or utcnow()) < nxt.starts_at and nxt.status not in ("locked", "settled")


def drop_pool():
    """Le carte speciali che possono uscire in più nelle bustine normali: Team of the Week aperti ed edizioni in
    corso con una % nelle bustine normali."""
    out = []
    for e in Expansion.query.filter(Expansion.active.is_(True), Expansion.drop_pct > 0):
        if not e.cards:
            continue
        if e.kind == "totw" and totw_open(e):
            out.append(e)
        elif e.kind == "limited" and e.starts_on <= _today() <= e.ends_on:
            out.append(e)
    return out


def _open_expansion_pack(pack):
    exp = db.session.get(Expansion, pack.expansion_id)
    if not exp or not exp.cards:
        raise ValueError("Questa espansione non ha carte")
    cards = [_give_special(pack.user_id, exp, card)
             for card in _rng.sample(exp.cards, min(len(exp.cards), max(1, exp.cards_per_pack or 1)))]
    pack.opened_at = utcnow()
    pack.contents_json = json.dumps(cards)
    return cards


def expansion_dict(exp, owned=None, admin=False):
    today = _today()
    if exp.kind == "totw":
        status = "da_confermare" if not exp.confirmed_at else "in_corso" if totw_open(exp) else (
            "sospesa" if not exp.active else "conclusa")
    else:
        status = "in_corso" if exp.active and exp.starts_on <= today <= exp.ends_on else (
            "futura" if today < exp.starts_on else "conclusa" if today > exp.ends_on else "sospesa")
    out = {"id": exp.id, "name": exp.name, "theme": exp.theme, "theme_label": THEMES.get(exp.theme, exp.theme),
           "starts_on": exp.starts_on.isoformat(), "ends_on": exp.ends_on.isoformat(), "status": status,
           "active": exp.active, "kind": exp.kind, "drop_pct": exp.drop_pct or 0, "force": exp.force,
           "match_id": exp.match_id, "packs_per_day": exp.packs_per_day or 1, "cards_per_pack": exp.cards_per_pack or 1,
           "cards": [{"id": c.id, "player_id": c.player_id, "title": c.title,
                      "image_url": f"/media/{c.image}" if c.image else None, "nth": c.nth,
                      **({"count": (owned or {}).get(c.id, 0)} if owned is not None else {})} for c in exp.cards]}
    if exp.kind == "totw":
        nxt = next_match_after(exp.match) if exp.match else None
        out["until"] = nxt.starts_at.isoformat() + "Z" if nxt else None
        out["until_label"] = f"vs {nxt.opponent.name}" if nxt else None
    if admin and exp.kind == "totw" and exp.match:
        stats_by = {s.player_id: s for s in exp.match.stats}
        for c in out["cards"]:
            st = stats_by.get(c["player_id"])
            c["why"] = rating_why(st) if st else "non ha giocato"
            c["rating"] = player_rating(st) if st else None
        out["ranking"] = [{"player_id": s.player_id, "rating": player_rating(s), "why": rating_why(s)}
                          for s in totw_candidates(exp.match, n=99)]
    if admin:
        found = dict(db.session.query(UserExpansionCard.card_id, db.func.count(UserExpansionCard.id)).filter(
            UserExpansionCard.card_id.in_([c.id for c in exp.cards] or [0])).group_by(UserExpansionCard.card_id).all())
        for c in out["cards"]:
            c["found"] = found.get(c["id"], 0)
        out["found_by"] = db.session.query(db.func.count(db.distinct(UserExpansionCard.user_id))).join(
            ExpansionCard, UserExpansionCard.card_id == ExpansionCard.id).filter(ExpansionCard.expansion_id == exp.id).scalar()
    return out


def expansions_for(user):
    """Nell'album: le espansioni iniziate (in corso o concluse), con le carte trovate dall'utente."""
    owned = {r.card_id: r.count for r in UserExpansionCard.query.filter_by(user_id=user.id)}
    today = _today()
    exps = Expansion.query.filter(Expansion.starts_on <= today).order_by(Expansion.starts_on.desc()).all()
    # i Team of the Week stanno tutti insieme nel loro raccoglitore (totw_binder), non qui
    return [expansion_dict(e, owned) for e in exps if e.kind != "totw" and e.cards
            and (e.active or any(owned.get(c.id) for c in e.cards))]


def totw_binder(user):
    """Il raccoglitore del Team of the Week: tutte le carte di tutte le settimane, dalla più recente. Per ognuna la
    partita, la volta numero quanto per quel giocatore e quante copie ha l'utente. Si vedono le carte trovate e
    quelle che si possono ancora trovare (le chiuse e non trovate no)."""
    owned = {r.card_id: r.count for r in UserExpansionCard.query.filter_by(user_id=user.id)}
    exps = Expansion.query.filter(Expansion.kind == "totw", Expansion.confirmed_at.isnot(None)).order_by(
        Expansion.confirmed_at.desc()).all()
    wished = set(card_wishes_of(user.id))
    cards, open_now = [], []
    for e in exps:
        is_open = totw_open(e)
        m = e.match
        label = f"vs {m.opponent.name}" if m else e.name
        when = m.starts_at.isoformat() + "Z" if m else None
        for c in e.cards:
            count = owned.get(c.id, 0)
            if is_open:
                open_now.append(c.player_id)
            cards.append({"id": c.id, "expansion_id": e.id, "player_id": c.player_id, "title": c.title,
                          "image_url": f"/media/{c.image}" if c.image else None, "nth": c.nth or 1,
                          "count": count, "match": label, "match_at": when, "open": is_open, "name": e.name,
                          "wished": c.id in wished})
    if not cards:
        return None
    nxt = next((e for e in exps if totw_open(e)), None)
    until = next_match_after(nxt.match) if nxt and nxt.match and not nxt.force else None
    return {"cards": cards, "found": sum(1 for c in cards if c["count"]), "total": len(cards), "open": open_now,
            "drop_pct": nxt.drop_pct if nxt else 0, "until_label": f"vs {until.opponent.name}" if until else None}


def showcase_cards(user):
    """Le carte che l'utente ha e può mettere in mostra nella Home, dalla più preziosa. Ognuna ha una chiave stabile
    (s:giocatore:rarità · x:extra/icon · j:maglia · t:Team of the Week · e:edizione speciale), la carta e la sezione
    dell'album dove sta. Valore: Icon › maglia diamante › extra › Team of the Week › edizioni › normali per rarità."""
    cands = []  # (valore, chiave, carta, sezione)
    for x in extras_of(user):
        if x["count"]:
            icon = x.get("kind") == "icon"
            cands.append((100 if icon else 80, f"x:{x['id']}", x, "icon" if icon else "extra"))
    for j in jerseys_of(user.id):
        if j["count"]:
            cands.append((90, f"j:{j['jersey']}", j, "maglie"))
    for c in (totw_binder(user) or {}).get("cards", []):
        if c["count"]:
            cands.append((70 + min(c["nth"], 9) / 10, f"t:{c['id']}", {"player_id": c["player_id"], "rarity": 3, "special": {
                "theme": "totw", "name": c["name"], "title": c["title"], "image_url": c["image_url"], "nth": c["nth"]}}, "album"))
    for e in expansions_for(user):
        for c in e["cards"]:
            if c.get("count"):
                cands.append((60, f"e:{c['id']}", {"player_id": c["player_id"], "rarity": 3, "special": {
                    "theme": e["theme"], "name": e["name"], "title": c["title"], "image_url": c["image_url"]}}, "album"))
    rows = UserSticker.query.filter(UserSticker.user_id == user.id, UserSticker.count > 0).all()
    numbers = {p.id: p.number for p in Player.query.filter(Player.id.in_([r.player_id for r in rows]))} if rows else {}
    for r in rows:
        cands.append((20 + r.rarity * 10 - (numbers.get(r.player_id) or 99) / 1000, f"s:{r.player_id}:{r.rarity}",
                      {"player_id": r.player_id, "rarity": r.rarity}, "album"))
    cands.sort(key=lambda c: -c[0])
    return [{**card, "key": key, "section": section} for _, key, card, section in cands]


def best_card(user):
    """La carta in mostra nella Home: quella scelta dall'utente (se ce l'ha ancora), altrimenti la più preziosa."""
    cards = showcase_cards(user)
    if not cards:
        return None
    chosen = next((c for c in cards if c["key"] == user.showcase), None) if user.showcase else None
    return {**(chosen or cards[0]), "chosen": bool(chosen)}


def set_showcase(user, key):
    """Sceglie la carta in mostra (chiave di showcase_cards) o, con None, torna alla più preziosa."""
    if key in (None, ""):
        user.showcase = None
        return
    if not any(c["key"] == key for c in showcase_cards(user)):
        raise ValueError("Questa carta non ce l'hai")
    user.showcase = key


def save_expansion_image(card, image, raw):
    """Immagine speciale della carta (es. con il cappello di Natale): sfondo tolto come per gli avatar pronti."""
    folder = upload_dir()
    avatar = build_avatar(image, ready=True)
    buf = io.BytesIO()
    avatar.save(buf, "PNG", optimize=True)
    name = f"avatars/exp-{card.id}-{hashlib.sha1(buf.getvalue()).hexdigest()[:12]}.png"
    (folder / name).write_bytes(buf.getvalue())
    card.image = name
