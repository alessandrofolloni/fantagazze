"""Avatar delle figurine dalle foto singole, sul Mac: scontorno del giocatore (funzione "solleva soggetto" del
sistema), ritocco leggermente cartonizzato, PNG trasparente pronto da caricare in Admin → Giocatori → Avatar pronto.

Uso (dalla cartella del progetto):
    backend/.venv/bin/python strumenti/figurine.py cartella-foto cartella-avatar
Ogni foto dà un PNG con lo stesso nome. Serve macOS 14 o più recente (lo scontorno è del sistema, gratis)."""
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from PIL import Image  # noqa: E402

from app.stickers import cartoon_cutout  # noqa: E402

TOOL = Path(__file__).with_name("scontorna.swift")


def build_tool(folder):
    exe = Path(folder) / "scontorna"
    subprocess.run(["swiftc", "-O", str(TOOL), "-o", str(exe)], check=True)
    return exe


def main(src, dst):
    src, dst = Path(src), Path(dst)
    dst.mkdir(parents=True, exist_ok=True)
    photos = sorted(p for p in src.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".heic", ".webp"})
    if not photos:
        sys.exit(f"Nessuna foto in {src}")
    with tempfile.TemporaryDirectory() as tmp:
        exe = build_tool(tmp)
        for photo in photos:
            cut = Path(tmp) / f"{photo.stem}.png"
            res = subprocess.run([str(exe), str(photo), str(cut)], capture_output=True, text=True)
            if res.returncode:
                print(f"✗ {photo.name}: {res.stderr.strip()}")
                continue
            out = dst / f"{photo.stem}.png"
            cartoon_cutout(Image.open(cut)).save(out)
            print(f"✓ {photo.name} → {out}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
