"""Difese di base contro chi prova a forzare l'app da fuori.

- Tentativi limitati su accesso, registrazione e segreti (niente password indovinate a forza di prove).
- Intestazioni di sicurezza su ogni risposta: niente pagine dentro altri siti, niente script da fuori.
I tentativi si contano nel database (tabella rate_hit), quindi valgono per tutti i processi e dopo un riavvio.
"""
from datetime import timedelta

from flask import current_app, jsonify, request

# nome: (tentativi, finestra in secondi)
LIMITS = {
    "login": (10, 15 * 60),
    "register": (5, 60 * 60),
    "invite": (15, 60 * 60),
    "feedback": (10, 60 * 60),
    "forgot": (3, 60 * 60),       # richieste di nuova password per la stessa email (da uno stesso indirizzo)
    "forgot_ip": (10, 60 * 60),   # …e in tutto da uno stesso indirizzo
    "reset": (10, 15 * 60),       # prove di codice di reset
}


def client_ip():
    # dietro il proxy di PythonAnywhere l'indirizzo vero è il primo di X-Forwarded-For
    forwarded = request.headers.get("X-Forwarded-For", "")
    return forwarded.split(",")[0].strip() or request.remote_addr or "?"


def too_many(name, key=""):
    """True se per questa azione (e questa chiave, per esempio l'email) si è superato il limite.
    I tentativi stanno nel database: valgono anche dopo un riavvio e tra più processi del server."""
    from .models import RateHit, db, utcnow
    if not current_app.config.get("RATE_LIMIT", True):
        return False
    limit, window = LIMITS[name]
    bucket = f"{client_ip()}|{key}"[:200]
    now = utcnow()
    since = now - timedelta(seconds=window)
    # pulizia: i tentativi vecchi di questa chiave non servono più
    RateHit.query.filter(RateHit.name == name, RateHit.bucket == bucket, RateHit.created_at < since).delete(
        synchronize_session=False)
    count = RateHit.query.filter(RateHit.name == name, RateHit.bucket == bucket).count()
    if count >= limit:
        db.session.commit()
        return True
    db.session.add(RateHit(name=name, bucket=bucket, created_at=now))
    db.session.commit()
    return False


def blocked_response():
    return jsonify(error="Troppi tentativi: riprova tra un po'"), 429


def reset():
    """Per i test."""
    from .models import RateHit, db
    RateHit.query.delete()
    db.session.commit()


CSP = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; "
       "connect-src 'self'; font-src 'self' data:; manifest-src 'self'; worker-src 'self'; frame-ancestors 'none'; "
       "object-src 'none'; base-uri 'self'; form-action 'self'")


def add_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault("Content-Security-Policy", CSP)
    if request.path.startswith("/api/"):  # dati personali: mai conservati in cache dal browser o da intermediari
        response.headers["Cache-Control"] = "no-store"
        response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
    if request.is_secure or request.headers.get("X-Forwarded-Proto") == "https":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    return response
