"""Crea le icone dell'app (telefono, browser) dallo stemma in frontend/public/brand/logo.png.

Lo lanciano da soli ./avvia.sh e ./pubblica.sh quando il logo cambia; a mano:
    python3 strumenti/icone.py
Serve Pillow (pip install pillow). Lo stemma è rotondo: viene ritagliato a cerchio e messo su fondo bordeaux.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

BORDEAUX = (122, 31, 43, 255)
INSET = 0.012  # taglia un filo di bordo: se il logo viene da uno screenshot, il contorno ha lo sfondo
PUBLIC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "frontend" / "public"


def round_logo(src, size):
    """Ritaglia il centro quadrato del logo e lo rende tondo (angoli trasparenti)."""
    w, h = src.size
    side = int(min(w, h) * (1 - 2 * INSET))
    square = src.crop(((w - side) // 2, (h - side) // 2, (w + side) // 2, (h + side) // 2))
    square = square.convert("RGBA").resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
    square.putalpha(mask.resize((size, size), Image.LANCZOS))
    return square


def icon(src, size, fill):
    """Logo tondo che occupa `fill` dell'icona, su fondo bordeaux."""
    canvas = Image.new("RGBA", (size, size), BORDEAUX)
    inner = int(size * fill)
    logo = round_logo(src, inner)
    canvas.alpha_composite(logo, ((size - inner) // 2, (size - inner) // 2))
    return canvas


def main():
    path = PUBLIC / "brand" / "logo.png"
    if not path.is_file():
        print(f"Nessun logo in {path}: lascio le icone come sono")
        return
    src = Image.open(path)
    round_logo(src, 512).save(PUBLIC / "brand" / "logo-tondo.png")
    round_logo(src, 64).save(PUBLIC / "favicon.png")
    icon(src, 180, 0.94).convert("RGB").save(PUBLIC / "apple-touch-icon.png")
    icon(src, 192, 0.96).save(PUBLIC / "icon-192.png")
    icon(src, 512, 0.96).save(PUBLIC / "icon-512.png")
    icon(src, 512, 0.78).save(PUBLIC / "icon-maskable-512.png")  # Android ritaglia i bordi: logo più piccolo
    print("Icone create dal logo della squadra")


if __name__ == "__main__":
    main()
