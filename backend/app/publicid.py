"""Identificativi pubblici dei compagni: al posto del numero progressivo del database (1, 2, 3…) l'app mostra
un codice che non si può indovinare né contare. Chi guarda le chiamate nel browser non ricava quanti utenti ci sono
né può provare gli indirizzi uno dopo l'altro. Il codice dipende da SECRET_KEY: non si può rifare da fuori."""
import base64
import hashlib
import hmac

from flask import current_app


def of(user_id):
    key = current_app.config["SECRET_KEY"].encode()
    digest = hmac.new(key, f"handle:{int(user_id)}".encode(), hashlib.sha256).digest()[:10]
    return base64.b32encode(digest).decode().rstrip("=").lower()


def resolve(handle, ids):
    """L'id vero di un codice, tra quelli ammessi (ids); None se non corrisponde a nessuno."""
    handle = str(handle or "")
    for uid in ids:
        if hmac.compare_digest(of(uid), handle):
            return uid
    return None
