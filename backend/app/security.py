"""Difese di base contro chi prova a forzare l'app da fuori.

- Tentativi limitati su accesso, registrazione e segreti (niente password indovinate a forza di prove).
- Intestazioni di sicurezza su ogni risposta: niente pagine dentro altri siti, niente script da fuori.
I contatori stanno in memoria (per processo): bastano a fermare le prove a raffica.
"""
import time
from collections import defaultdict, deque

from flask import current_app, jsonify, request

_hits = defaultdict(deque)

# nome: (tentativi, finestra in secondi)
LIMITS = {
    "login": (10, 15 * 60),
    "register": (5, 60 * 60),
    "invite": (15, 60 * 60),
    "feedback": (10, 60 * 60),
}


def client_ip():
    # dietro il proxy di PythonAnywhere l'indirizzo vero è il primo di X-Forwarded-For
    forwarded = request.headers.get("X-Forwarded-For", "")
    return forwarded.split(",")[0].strip() or request.remote_addr or "?"


def too_many(name, key=""):
    """True se per questa azione (e questa chiave, per esempio l'email) si è superato il limite."""
    if not current_app.config.get("RATE_LIMIT", True):
        return False
    limit, window = LIMITS[name]
    now = time.monotonic()
    q = _hits[(name, client_ip(), key)]
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        return True
    q.append(now)
    return False


def blocked_response():
    return jsonify(error="Troppi tentativi: riprova tra un po'"), 429


def reset():
    """Per i test."""
    _hits.clear()


CSP = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; "
       "connect-src 'self'; font-src 'self' data:; manifest-src 'self'; worker-src 'self'; frame-ancestors 'none'; "
       "object-src 'none'; base-uri 'self'; form-action 'self'")


def add_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault("Content-Security-Policy", CSP)
    if request.is_secure or request.headers.get("X-Forwarded-Proto") == "https":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    return response
