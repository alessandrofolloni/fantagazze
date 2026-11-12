import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _list(value):
    return [v.strip().lower() for v in (value or "").split(",") if v.strip()]


DEV_SECRET = "dev-secret-change-me-in-production-please-32b"


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", DEV_SECRET)
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", f"sqlite:///{BASE_DIR / 'instance' / 'fanta.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Email registrate con questi indirizzi diventano admin automaticamente.
    ADMIN_EMAILS = _list(os.environ.get("ADMIN_EMAILS"))
    # Se impostato, serve per registrarsi (lo condividi solo in squadra).
    INVITE_CODE = os.environ.get("INVITE_CODE", "")
    CORS_ORIGINS = _list(os.environ.get("CORS_ORIGINS")) or ["http://localhost:5173"]

    # Regole del gioco
    STARTING_POINTS = int(os.environ.get("STARTING_POINTS", 1000))
    MATCH_BONUS = int(os.environ.get("MATCH_BONUS", 100))
    MIN_STAKE = int(os.environ.get("MIN_STAKE", 10))
    # Forza della nostra squadra (1-5), usata per stimare i risultati di squadra.
    TEAM_STRENGTH = float(os.environ.get("TEAM_STRENGTH", 3))
    TEAM_NAME = os.environ.get("TEAM_NAME", "Gazze Bulls")
    LEAGUE_NAME = os.environ.get("LEAGUE_NAME", "Prima Divisione maschile · Reggio Emilia")

    TOKEN_DAYS = 60
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # richieste più grandi (foto comprese) vengono rifiutate
    # Pronostico del risultato esatto: punti a chi indovina
    PREDICTION_PRIZE = int(os.environ.get("PREDICTION_PRIZE", 150))
    # Multiple: quante scommesse al massimo e tetto alla quota totale
    # multiple da 2 a MULTIPLE_MAX_LEGS scommesse; da SUPER_MULTIPLE_LEGS in su è una "super multipla"
    MULTIPLE_MAX_LEGS = int(os.environ.get("MULTIPLE_MAX_LEGS", 10))
    SUPER_MULTIPLE_LEGS = int(os.environ.get("SUPER_MULTIPLE_LEGS", 5))
    MULTIPLE_MAX_ODDS = float(os.environ.get("MULTIPLE_MAX_ODDS", 500))  # tetto alla quota totale
    # Segnalazioni ("Segnala un problema"): arrivano per email a REPORT_EMAIL, spedite con questo account.
    # Con Gmail: MAIL_SERVER=smtp.gmail.com, MAIL_PORT=587, MAIL_USERNAME=l'indirizzo, MAIL_PASSWORD=una
    # "password per le app" (Account Google → Sicurezza → Password per le app), non quella normale.
    REPORT_EMAIL = os.environ.get("REPORT_EMAIL", "")
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", 587))
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
    # Indirizzo pubblico dell'app (per i link nelle email, es. https://miosito.it): senza, le email con link non partono.
    # Non si ricava dalla richiesta: l'intestazione Host la può falsificare chiunque.
    PUBLIC_URL = os.environ.get("PUBLIC_URL", "").rstrip("/")
    RESET_MINUTES = int(os.environ.get("RESET_MINUTES", 30))  # quanto vale il link per la nuova password
    # Informativa privacy: chi gestisce l'app e come contattarlo (obbligatori per mostrarla completa)
    PRIVACY_NAME = os.environ.get("PRIVACY_NAME", "")
    PRIVACY_EMAIL = os.environ.get("PRIVACY_EMAIL", "")
    PRIVACY_ADDRESS = os.environ.get("PRIVACY_ADDRESS", "")
    PRIVACY_HOSTING = os.environ.get("PRIVACY_HOSTING", "")  # es. "PythonAnywhere (Regno Unito/Unione europea)"
    BACKUP_DIR = os.environ.get("BACKUP_DIR", "")  # di base backend/instance/backup
    BACKUP_KEEP = int(os.environ.get("BACKUP_KEEP", 14))  # quante copie notturne tenere
    FEEDBACK_PER_DAY = int(os.environ.get("FEEDBACK_PER_DAY", 5))  # segnalazioni al giorno per utente
    # Notifiche push (chiavi VAPID: le crea ./avvia.sh o installa.sh)
    VAPID_PUBLIC_KEY = os.environ.get("VAPID_PUBLIC_KEY", "")
    VAPID_PRIVATE_KEY = os.environ.get("VAPID_PRIVATE_KEY", "")
    VAPID_SUBJECT = os.environ.get("VAPID_SUBJECT", "mailto:admin@fantagazze.it")
    # Premi di fine girone (si vedono in classifica)
    SEASON_END = os.environ.get("SEASON_END", "2027-01-31")  # fine del girone di ritorno
    PRIZE_FIRST = os.environ.get("PRIZE_FIRST", "Cena offerta al Ghigiu Risto Pub")
    PRIZE_LAST = os.environ.get("PRIZE_LAST", "Porta le paste all'allenamento")
    # Per vincere il primo premio: almeno tante giocate (singole o multiple) in tutto...
    PRIZE_MIN_BETS = int(os.environ.get("PRIZE_MIN_BETS", 10))
    # ...e aver giocato in almeno questa frazione delle giornate chiuse (0.5 = metà, arrotondata per eccesso)
    PRIZE_MIN_MATCH_SHARE = float(os.environ.get("PRIZE_MIN_MATCH_SHARE", 0.5))
    # Proposte di giocate valutate dall'AI: attive solo se c'è la chiave
    ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
    PROPOSALS_PER_MATCH = int(os.environ.get("PROPOSALS_PER_MATCH", 8))  # valutazioni per utente e partita
    PUBLISHED_PER_MATCH = int(os.environ.get("PUBLISHED_PER_MATCH", 3))  # pubblicate per utente e partita
    # ./avvia.sh prova: si entra senza password come admin (solo sul database di prova)
    PROVA = os.environ.get("PROVA") == "1" and "prova" in SQLALCHEMY_DATABASE_URI
    # immagini caricate (foto, avatar delle figurine, maglia): accanto al database, mai sovrascritte dagli aggiornamenti
    UPLOAD_DIR = os.environ.get("UPLOAD_DIR", str(BASE_DIR / "instance" / "uploads"))
    FRONTEND_DIST = os.environ.get("FRONTEND_DIST", str(BASE_DIR.parent / "frontend" / "dist"))


class TestConfig(Config):
    TESTING = True
    RATE_LIMIT = False  # i test registrano tanti account dallo stesso indirizzo; il limite si prova a parte
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    UPLOAD_DIR = os.environ.get("TEST_UPLOAD_DIR", "/tmp/fantagazze-test-uploads")
    ADMIN_EMAILS = ["admin@test.it"]
    INVITE_CODE = ""
    PUBLIC_URL = "https://fanta.test"
