"""Nome dei punti e moneta: l'admin può chiamarli come vuole (es. «Bullini») e mettere nella moneta un'immagine sua
(per esempio la prima figurina azzurra). Solo per la squadra, gli altri vedono il solito «pt»."""
import hashlib
import io

from PIL import Image

from . import stickers
from .models import Setting, db

DEFAULT = "pt"


def _get( key):
    row = db.session.get(Setting, key)
    return row.value if row else ""


def _put( key, value):
    row = db.session.get(Setting, key) or Setting(key=key)
    row.value = value
    db.session.add(row)


def get():
    """{"name": nome dei punti, "coin_url": immagine della moneta o None}"""
    coin = _get("currency_coin")
    return {"name": _get("currency_name") or DEFAULT, "coin_url": f"/media/{coin}" if coin else None}


def set_name( name):
    name = (name or "").strip()[:12]
    _put("currency_name", name if name and name != DEFAULT else "")


def set_coin( image):
    """Immagine della moneta: quadrata, ritagliata al centro, 160 px."""
    img = image.convert("RGBA")
    side = min(img.size)
    left, top = (img.width - side) // 2, (img.height - side) // 2
    img = img.crop((left, top, left + side, top + side)).resize((160, 160), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    name = f"coin/{hashlib.sha1(buf.getvalue()).hexdigest()[:12]}.png"
    (stickers.upload_dir() / "coin").mkdir(parents=True, exist_ok=True)
    (stickers.upload_dir() / name).write_bytes(buf.getvalue())
    _put("currency_coin", name)


def clear_coin():
    _put("currency_coin", "")
