#!/usr/bin/env bash
# Installa o aggiorna FantaGazze su PythonAnywhere. Si lancia da una console Bash di PythonAnywhere:
#   unzip -o fantavolley.zip -d fantavolley && bash fantavolley/installa.sh
# I dati (database) e le impostazioni (backend/.env) già presenti sul server non vengono mai sovrascritti.
set -euo pipefail

APP="$(cd "$(dirname "$0")" && pwd)"
BACK="$APP/backend"
SITE="$(echo "$USER" | tr '[:upper:]' '[:lower:]')"
PY="${PY:-python3.11}"
DB="$BACK/instance/fanta.db"
WSGI="${WSGI_FILE:-/var/www/${SITE}_pythonanywhere_com_wsgi.py}"

say() { printf '\033[1;34m▸ %s\033[0m\n' "$*"; }
fail() { printf '\033[1;31m✗ %s\033[0m\n' "$*" >&2; exit 1; }

command -v "$PY" >/dev/null || fail "Manca $PY: crea la web app con Python 3.11"
[ -f "$WSGI" ] || fail "Prima crea la web app: scheda Web → Add a new web app → Manual configuration → Python 3.11"

if [ -z "${SKIP_PIP:-}" ]; then
  say "Installo le librerie Python (la prima volta ci mette un minuto)"
  "$PY" -m pip install --user --quiet --disable-pip-version-check -r "$BACK/requirements.txt"
fi

if [ ! -f "$BACK/.env" ]; then
  say "Prima installazione: creo le impostazioni (backend/.env) con una chiave segreta nuova"
  { grep -v '^SECRET_KEY=' "$APP/config-server.env"
    echo "SECRET_KEY=$("$PY" -c 'import secrets; print(secrets.token_urlsafe(48))')"
  } > "$BACK/.env"
fi

if ! grep -q '^VAPID_PUBLIC_KEY=.' "$BACK/.env"; then
  say "Creo le chiavi per le notifiche sul telefono"
  [ -n "$(tail -c1 "$BACK/.env")" ] && echo >> "$BACK/.env"  # se manca l'a capo finale
  (cd / && "$PY" -c "import sys; sys.path.insert(0, '$BACK'); from app.push import new_keys; print(new_keys())") >> "$BACK/.env"
fi

mkdir -p "$BACK/instance/backup"
if [ -f "$DB" ]; then
  say "Copia di sicurezza del database prima dell'aggiornamento"
  cp "$DB" "$BACK/instance/backup/fanta-$(date +%Y%m%d-%H%M%S).db"
  ls -1t "$BACK/instance/backup"/fanta-*.db | tail -n +11 | while read -r old; do rm -f -- "$old"; done
elif [ -f "$APP/primo-database.db" ]; then
  say "Prima installazione: porto online i dati che avevi sul computer"
  cp "$APP/primo-database.db" "$DB"
fi
rm -f "$APP/primo-database.db"

# crea le tabelle nuove, aggiunge le colonne nate con l'aggiornamento e controlla che le impostazioni siano lette
CODE="$(cd / && "$PY" -c "import sys; sys.path.insert(0, '$BACK'); from wsgi import app; print(app.config['INVITE_CODE'])")"

# giocate fatte prima di una regola e oggi non più permesse (per esempio la stessa scommessa da sola e in una multipla):
# quelle di partite non ancora iniziate vengono annullate, i punti tornano e chi le aveva fatte riceve una notifica.
# Se non c'è niente da correggere non fa nulla; un errore qui non ferma l'installazione.
say "Controllo le giocate non permesse"
(cd "$BACK" && FLASK_APP=wsgi "$PY" -m flask controlla-giocate --applica) || echo "  (controllo saltato: non è un problema)"
# una bustina per ogni giocata vinta, anche dopo un ricalcolo: dà quelle che mancano (mai due per la stessa)
say "Controllo le bustine delle giocate vinte"
(cd "$BACK" && FLASK_APP=wsgi "$PY" -m flask controlla-bustine) || echo "  (controllo saltato: non è un problema)"

say "Collego la web app e la riavvio"
cat > "$WSGI" <<EOF
# Scritto da fantavolley/installa.sh
import sys

path = "$BACK"
if path not in sys.path:
    sys.path.insert(0, path)

from wsgi import app as application  # noqa: E402
EOF

echo
say "Fatto! FantaGazze è online su https://${SITE}.pythonanywhere.com"
echo "  Codice squadra per registrarsi: ${CODE:-nessuno, registrazione libera}"
echo "  Impostazioni: $BACK/.env (dopo una modifica, premi Reload nella scheda Web)"
