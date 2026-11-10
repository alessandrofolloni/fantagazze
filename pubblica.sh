#!/usr/bin/env bash
# Prepara il pacchetto da caricare su PythonAnywhere: pubblicazione/fantavolley.zip
#   ./pubblica.sh
# Poi su PythonAnywhere: carica lo zip (scheda Files) e in una console Bash lancia
#   unzip -o fantavolley.zip -d fantavolley && bash fantavolley/installa.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
OUT="$ROOT/pubblicazione"
STAGE="$OUT/fantavolley"

say() { printf '\033[1;34m▸ %s\033[0m\n' "$*"; }
fail() { printf '\033[1;31m✗ %s\033[0m\n' "$*" >&2; exit 1; }

[ -f "$ROOT/backend/.env" ] || fail "Manca backend/.env: lancia prima ./avvia.sh una volta"
[ -x "$ROOT/backend/.venv/bin/python" ] || fail "Lancia prima ./avvia.sh una volta (installa tutto)"

say "Controllo che tutto funzioni (test)"
(cd "$ROOT/backend" && .venv/bin/python -m pytest -q >/dev/null) || fail "Alcuni test non passano: niente pubblicazione"

# Icone dell'app dallo stemma (frontend/public/brand/logo.png), quando il logo è nuovo o cambiato
if [ -f "$ROOT/frontend/public/brand/logo.png" ] && [ "$ROOT/frontend/public/brand/logo.png" -nt "$ROOT/frontend/public/icon-512.png" ]; then
  if python3 -c 'import PIL' 2>/dev/null; then
    say "Creo le icone dal logo della squadra"
    python3 "$ROOT/strumenti/icone.py"
  else
    echo "  (per creare le icone dal logo serve Pillow: python3 -m pip install pillow)"
  fi
fi

say "Compilo l'app"
(cd "$ROOT/frontend" && npm run build --silent >/dev/null)

say "Preparo il pacchetto"
rm -rf "$STAGE" "$OUT/fantavolley.zip"
mkdir -p "$STAGE/backend" "$STAGE/frontend"
cp -R "$ROOT/backend/app" "$ROOT/backend/wsgi.py" "$ROOT/backend/requirements.txt" "$STAGE/backend/"
cp -R "$ROOT/frontend/dist" "$STAGE/frontend/dist"
cp "$ROOT/deploy/pythonanywhere/installa.sh" "$STAGE/installa.sh"
# impostazioni della squadra (codice squadra, admin…) senza chiave segreta e senza database locale:
# sul server la chiave si crea nuova
grep -v -E '^(SECRET_KEY|DATABASE_URL|PROVA|VAPID_PUBLIC_KEY|VAPID_PRIVATE_KEY)=' "$ROOT/backend/.env" > "$STAGE/config-server.env"
# i dati veri (rosa, account) vanno online solo alla prima installazione, se sul server non c'è ancora niente
if [ -f "$ROOT/backend/instance/fanta.db" ] && [ "${SENZA_DATI:-}" != "1" ]; then
  cp "$ROOT/backend/instance/fanta.db" "$STAGE/primo-database.db"
fi
find "$STAGE" -name __pycache__ -type d -prune -exec rm -rf {} +

(cd "$STAGE" && zip -qr "$OUT/fantavolley.zip" .)
rm -rf "$STAGE"

echo
say "Pronto: pubblicazione/fantavolley.zip ($(du -h "$OUT/fantavolley.zip" | cut -f1))"
echo "  Su PythonAnywhere: scheda Files → carica lo zip nella cartella home"
echo "  Poi scheda Consoles → Bash e incolla:"
echo "    unzip -o fantavolley.zip -d fantavolley && bash fantavolley/installa.sh"
