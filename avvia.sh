#!/usr/bin/env bash
# Avvia FantaGazze con un solo comando.
#   ./avvia.sh         app vera (database backend/instance/fanta.db, impostazioni in backend/.env)
#   ./avvia.sh prova   app di prova con dati finti, su un database separato (backend/instance/prova.db)
# Al primo avvio installa da solo le dipendenze; poi solo quello che è cambiato.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
BACK="$ROOT/backend"
FRONT="$ROOT/frontend"
MODE="${1:-}"
[ -z "$MODE" ] || [ "$MODE" = "prova" ] || { echo "Uso: ./avvia.sh  oppure  ./avvia.sh prova" >&2; exit 1; }
# la prova gira su un'altra porta: così browser e telefono tengono separati accessi e dati
if [ "$MODE" = "prova" ]; then PORT="${PORT:-5050}"; else PORT="${PORT:-5001}"; fi

say() { printf '\033[1;34m▸ %s\033[0m\n' "$*"; }
fail() { printf '\033[1;31m✗ %s\033[0m\n' "$*" >&2; exit 1; }

command -v python3 >/dev/null || fail "Serve Python 3.11+ (https://www.python.org/downloads/)"
command -v npm >/dev/null || fail "Serve Node.js 20+ (https://nodejs.org/)"
python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' || fail "Serve Python 3.11 o più recente"

# Backend: virtualenv e dipendenze (reinstalla solo se requirements.txt cambia)
if [ ! -x "$BACK/.venv/bin/python" ]; then
  say "Creo l'ambiente Python"
  python3 -m venv "$BACK/.venv"
fi
if [ ! -f "$BACK/.venv/.installed" ] || [ "$BACK/requirements.txt" -nt "$BACK/.venv/.installed" ]; then
  say "Installo le dipendenze Python"
  "$BACK/.venv/bin/pip" install -q --disable-pip-version-check -r "$BACK/requirements.txt"
  touch "$BACK/.venv/.installed"
fi

# Icone dell'app dallo stemma (frontend/public/brand/logo.png), quando il logo è nuovo o cambiato
if [ -f "$FRONT/public/brand/logo.png" ] && [ "$FRONT/public/brand/logo.png" -nt "$FRONT/public/icon-512.png" ]; then
  if python3 -c 'import PIL' 2>/dev/null; then
    say "Creo le icone dal logo della squadra"
    python3 "$ROOT/strumenti/icone.py"
  else
    echo "  (per creare le icone dal logo serve Pillow: python3 -m pip install pillow)"
  fi
fi

# Frontend: dipendenze e build (ricompila solo se qualcosa è cambiato)
if [ ! -d "$FRONT/node_modules" ] || [ "$FRONT/package-lock.json" -nt "$FRONT/node_modules/.package-lock.json" ]; then
  say "Installo le dipendenze del frontend"
  (cd "$FRONT" && npm ci --no-audit --no-fund --loglevel=error)
fi
if [ ! -f "$FRONT/dist/index.html" ] || [ -n "$(find "$FRONT/src" "$FRONT/public" "$FRONT/index.html" "$FRONT/vite.config.js" -newer "$FRONT/dist/index.html" -print -quit)" ]; then
  say "Compilo l'app"
  (cd "$FRONT" && npm run build --silent >/dev/null)
fi

cd "$BACK"
if [ ! -f "$BACK/.env" ]; then
  say "Primo avvio: configuro backend/.env"
  read -r -p "  La tua email (sarai l'admin): " ADMIN
  SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
  sed -e "s|^SECRET_KEY=.*|SECRET_KEY=$SECRET|" -e "s|^ADMIN_EMAILS=.*|ADMIN_EMAILS=$ADMIN|" \
    "$BACK/.env.example" > "$BACK/.env"
  echo "  Fatto. Altre impostazioni (codice squadra, forza squadra…) sono in backend/.env"
fi

# Chiavi per le notifiche push: create una volta sola
if [ -f "$BACK/.env" ] && ! grep -q '^VAPID_PUBLIC_KEY=.' "$BACK/.env"; then
  say "Creo le chiavi per le notifiche sul telefono"
  [ -n "$(tail -c1 "$BACK/.env")" ] && echo >> "$BACK/.env"  # se manca l'a capo finale
  .venv/bin/flask --app wsgi vapid-keys >> "$BACK/.env"
fi

# Porta occupata: se è una FantaGazze lanciata prima da questa cartella la fermo, altrimenti spiego cosa fare
if command -v lsof >/dev/null; then
  for pid in $(lsof -tiTCP:"$PORT" -sTCP:LISTEN 2>/dev/null); do
    if ps -o command= -p "$pid" | grep -q "$BACK/.venv"; then
      say "Fermo la FantaGazze già avviata in precedenza (processo $pid)"
      kill "$pid"
      for _ in $(seq 1 20); do kill -0 "$pid" 2>/dev/null || break; sleep 0.25; done
    else
      fail "La porta $PORT è usata da un altro programma. Usane un'altra: PORT=5002 ./avvia.sh"
    fi
  done
fi

mkdir -p "$BACK/instance"
if [ "$MODE" = "prova" ]; then
  # variabile d'ambiente: ha la precedenza su backend/.env, il database vero non viene toccato
  export DATABASE_URL="sqlite:///$BACK/instance/prova.db" PROVA=1
  say "Modalità prova: database separato con dati finti"
  .venv/bin/flask --app wsgi prova-setup
elif [ -z "${DATABASE_URL:-}" ] && ! grep -q '^DATABASE_URL=' "$BACK/.env" && [ -f "$BACK/instance/fanta.db" ]; then
  # copia di sicurezza a ogni avvio (tengo le ultime 10): se un aggiornamento va storto si torna indietro
  mkdir -p "$BACK/instance/backup"
  cp "$BACK/instance/fanta.db" "$BACK/instance/backup/fanta-$(date +%Y%m%d-%H%M%S).db"
  ls -1t "$BACK/instance/backup"/fanta-*.db | tail -n +11 | while read -r old; do rm -f -- "$old"; done
fi

LAN_IP="$(ipconfig getifaddr en0 2>/dev/null || hostname -I 2>/dev/null | awk '{print $1}' || true)"
echo
say "FantaGazze è su  http://localhost:$PORT"
[ -n "$LAN_IP" ] && say "Dal telefono (stessa Wi-Fi):  http://$LAN_IP:$PORT"
if [ "$MODE" = "prova" ]; then
  echo "  Si entra direttamente come admin, senza password. C'è già una partita in corso da scoutare."
  echo "  Per ripartire da zero: cancella backend/instance/prova.db"
fi
echo "  Ctrl+C per fermare"
echo

# apre il browser appena il server risponde (NO_BROWSER=1 per evitarlo)
[ -z "${NO_BROWSER:-}" ] && ( for _ in $(seq 1 30); do
    if curl -fs "http://127.0.0.1:$PORT/api/health" >/dev/null 2>&1; then
      command -v open >/dev/null && open "http://localhost:$PORT" || true
      command -v xdg-open >/dev/null && xdg-open "http://localhost:$PORT" >/dev/null 2>&1 || true
      break
    fi
    sleep 0.5
  done ) &

exec .venv/bin/flask --app wsgi run --host 0.0.0.0 --port "$PORT"
