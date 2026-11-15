from pathlib import Path

import click
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from .config import DEV_SECRET, Config
from .models import User, db


def _add_missing_columns():
    """create_all non aggiunge colonne a tabelle esistenti: qui le colonne nate dopo la prima versione."""
    added = {
        "user": {"is_scorer": "BOOLEAN NOT NULL DEFAULT false", "player_id": "INTEGER REFERENCES player(id)", "token_version": "INTEGER NOT NULL DEFAULT 0",
                 "privacy_accepted_at": "DATETIME", "privacy_version": "VARCHAR(10)", "showcase": "VARCHAR(40)"},
        "bet": {"boost": "INTEGER", "boost_pct": "INTEGER"},
        "trade": {"kind": "VARCHAR(8) NOT NULL DEFAULT 'sticker'", "give_card_id": "INTEGER", "want_card_id": "INTEGER"},
        "pack": {"expansion_id": "INTEGER"},
        "extra_card": {"kind": "VARCHAR(8) NOT NULL DEFAULT 'extra'"},
        "expansion": {"packs_per_day": "INTEGER NOT NULL DEFAULT 1", "cards_per_pack": "INTEGER NOT NULL DEFAULT 1",
                      "kind": "VARCHAR(10) NOT NULL DEFAULT 'limited'", "match_id": "INTEGER", "drop_pct": "INTEGER NOT NULL DEFAULT 0",
                      "force": "VARCHAR(6)", "confirmed_at": "DATETIME"},
        "expansion_card": {"nth": "INTEGER"},
        "match": {"venue": "VARCHAR(120)", "address": "VARCHAR(200)", "in_calendar": "BOOLEAN NOT NULL DEFAULT 0",
                  "set_scores_json": "TEXT", "subs": "INTEGER", "timeouts": "INTEGER", "reminded_at": "TIMESTAMP",
                  "is_test": "BOOLEAN NOT NULL DEFAULT false"},
        "bet_option": {"proposed_by_id": "INTEGER REFERENCES \"user\"(id)", "note": "VARCHAR(200)",
                       "raw_probability": "FLOAT"},
        "scout_event": {"from_zone": "INTEGER", "to_zone": "INTEGER", "opp_number": "INTEGER",
                        "fx": "FLOAT", "fy": "FLOAT", "tx": "FLOAT", "ty": "FLOAT", "quality": "VARCHAR(4)",
                        "client_id": "VARCHAR(40)"},
        "player": {"photo": "VARCHAR(120)", "avatar": "VARCHAR(120)", "absent": "BOOLEAN NOT NULL DEFAULT false"},
        "player_stat": {"sets_played": "INTEGER NOT NULL DEFAULT 0", "sets_started": "INTEGER NOT NULL DEFAULT 0",
                        "red_card": "BOOLEAN NOT NULL DEFAULT false", "attack_errors": "INTEGER NOT NULL DEFAULT 0",
                        "other_errors": "INTEGER NOT NULL DEFAULT 0", "blocked": "INTEGER NOT NULL DEFAULT 0",
                        "attacks_in_play": "INTEGER NOT NULL DEFAULT 0", "serves_in_play": "INTEGER NOT NULL DEFAULT 0",
                        "extra_json": "TEXT"},
    }
    inspector = db.inspect(db.engine)
    for table, columns in added.items():
        existing = {c["name"] for c in inspector.get_columns(table)}
        for name, ddl in columns.items():
            if name not in existing:
                db.session.execute(db.text(f'ALTER TABLE "{table}" ADD COLUMN {name} {ddl}'))
    db.session.commit()


def create_app(config=Config):
    app = Flask(__name__)
    app.config.from_object(config)
    key = app.config["SECRET_KEY"]
    if len(key) < 32 and key != DEV_SECRET and not app.testing:
        raise RuntimeError("SECRET_KEY troppo corta: servono almeno 32 caratteri casuali "
                           "(per crearla: python3 -c \"import secrets; print(secrets.token_urlsafe(48))\")")
    if app.config["SECRET_KEY"] == DEV_SECRET and not app.testing:
        # senza chiave segreta chiunque potrebbe fingersi admin: meglio non partire
        raise RuntimeError("SECRET_KEY mancante: controlla che esista backend/.env (lo crea ./avvia.sh)")
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    CORS(app, origins=app.config["CORS_ORIGINS"])
    from .security import add_headers

    app.after_request(add_headers)

    @app.errorhandler(413)
    def too_large(err):
        return jsonify(error="File troppo grande"), 413

    from .routes.admin import bp as admin_bp
    from .routes.auth import bp as auth_bp
    from .routes.game import bp as game_bp
    from .routes.scout import bp as scout_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(game_bp, url_prefix="/api")
    app.register_blueprint(admin_bp, url_prefix="/api/admin")
    app.register_blueprint(scout_bp, url_prefix="/api/scout")

    @app.errorhandler(ValueError)
    def bad_value(err):
        return jsonify(error=str(err)), 400

    @app.before_request
    def reminders():
        # promemoria "chiude tra poco": controllati al passaggio delle richieste (al massimo ogni 5 minuti)
        if request.path.startswith("/api/") and not app.testing:
            from .push import maybe_remind

            maybe_remind()

    @app.get("/api/health")
    def health():
        return {"ok": True}

    # immagini caricate: avatar delle figurine (nomi con impronta, quindi non indovinabili e mai vecchi in cache)
    @app.get("/media/<path:path>")
    def media(path):
        if not path.startswith(("avatars/", "jerseys/", "extras/")):
            return jsonify(error="Not found"), 404
        res = send_from_directory(app.config["UPLOAD_DIR"], path, max_age=31536000)
        return res

    # In produzione Flask serve anche la PWA compilata (frontend/dist).
    dist = Path(app.config["FRONTEND_DIST"])

    @app.get("/", defaults={"path": ""})
    @app.get("/<path:path>")
    def spa(path):
        if path.startswith("api/"):
            return jsonify(error="Not found"), 404
        if path and (dist / path).is_file():
            return send_from_directory(dist, path)
        if (dist / "index.html").is_file():
            return send_from_directory(dist, "index.html")
        return "Frontend non compilato: esegui `npm run build` in frontend/", 404

    with app.app_context():
        db.create_all()
        _add_missing_columns()

    @app.cli.command("backup-db")
    @click.option("--dir", "folder", default=None, help="Dove salvare le copie (di base backend/instance/backup)")
    @click.option("--keep", default=None, type=int, help="Quante copie tenere (di base BACKUP_KEEP, 14)")
    def backup_db(folder, keep):
        """Copia di tutto il database (per un'attività programmata, ogni notte). Tiene le ultime copie e cancella le
        più vecchie. Porta la cartella fuori dal server (altro disco, cloud) con uno strumento tuo: una copia sullo
        stesso disco non protegge da un guasto."""
        from .backup import backup_database

        path, removed = backup_database(folder, keep)
        click.echo(f"Copia salvata: {path} (cancellate {removed} copie vecchie)")

    @app.cli.command("controlla-bustine")
    def check_win_packs():
        """Controllo: una bustina per ogni giocata vinta (singola o multipla) di ogni giornata chiusa. Dà quelle che
        mancano e avvisa chi le riceve; se è tutto a posto non fa niente."""
        from . import features, stickers

        if not features.on("stickers"):
            click.echo("Le figurine sono spente.")
            return
        given = stickers.grant_missing_win_packs()
        click.echo("Tutte le bustine per le giocate vinte c'erano già." if not given
                   else f"Date {sum(given.values())} bustine mancanti a {len(given)} persone.")

    @app.cli.command("controlla-giocate")
    @click.option("--applica", is_flag=True, help="Annulla davvero quelle ancora annullabili e restituisci i punti")
    def check_plays(applica):
        """Elenca le giocate in attesa che oggi non sarebbero permesse (per esempio la stessa scommessa da sola e in
        una multipla). Senza --applica non cambia niente; con --applica annulla quelle di partite non ancora
        iniziate, restituisce i punti e avvisa chi le aveva fatte."""
        from . import checks

        problems = checks.find()
        if not problems:
            click.echo("Nessuna giocata da correggere.")
            return
        for p in problems:
            stato = "annullabile" if p["open"] else "partita già iniziata: da gestire a mano"
            click.echo(f"- {p['user']}: {p['label']} ({p['stake']} pt) · {p['why']} · {stato}")
        if not applica:
            click.echo(f"\n{len(problems)} da correggere. Per annullarle: flask --app wsgi controlla-giocate --applica")
            return
        done, manual = checks.apply(problems)
        click.echo(f"\nAnnullate {len(done)}, punti restituiti. Da gestire a mano: {len(manual)}.")

    @app.cli.command("make-admin")
    @click.argument("email")
    def make_admin(email):
        """Rende admin un utente già registrato."""
        user = User.query.filter_by(email=email.lower()).first()
        if not user:
            raise click.ClickException("Utente non trovato")
        user.is_admin = True
        db.session.commit()
        click.echo(f"{user.name} ora è admin")

    @app.cli.command("vapid-keys")
    def vapid_keys():
        """Stampa una coppia di chiavi per le notifiche push, da aggiungere a .env."""
        from .push import new_keys

        click.echo(new_keys())

    @app.cli.command("promemoria")
    def promemoria():
        """Manda i promemoria per le partite che chiudono tra poco (per un'attività programmata)."""
        from .push import remind_closing

        click.echo(f"Partite con promemoria: {remind_closing()}")

    @app.cli.command("prova-setup")
    def prova_setup():
        """Riempie il database di prova (solo con ./avvia.sh prova)."""
        if "prova" not in app.config["SQLALCHEMY_DATABASE_URI"]:
            raise click.ClickException("Solo sul database di prova: usa ./avvia.sh prova")
        from .prova import setup

        click.echo(setup())

    return app
