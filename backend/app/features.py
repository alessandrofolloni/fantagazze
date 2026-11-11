"""Funzioni dell'app che l'admin accende o spegne: scommesse, scout e campetto con le direzioni d'attacco.
Con tutto spento restano rosa, partite e statistiche inserite a mano."""
from functools import wraps

from flask import jsonify

from .models import Setting, db

DEFAULTS = {"bets": True, "scout": True, "court": False, "stickers": True}
OFF = {"bets": "Le scommesse non sono attive in questa squadra",
       "scout": "Lo scout non è attivo in questa squadra",
       "court": "Il campetto con le direzioni non è attivo in questa squadra",
       "stickers": "Le figurine non sono attive in questa squadra"}


def get():
    saved = {s.key.removeprefix("feature_"): s.value == "1"
             for s in Setting.query.filter(Setting.key.like("feature_%"))}
    out = {k: saved.get(k, v) for k, v in DEFAULTS.items()}
    out["court"] = out["court"] and out["scout"]  # il campetto vive dentro lo scout
    return out


def on(name):
    return get()[name]


def update(data):
    for key in DEFAULTS:
        if key in data:
            row = db.session.get(Setting, f"feature_{key}") or Setting(key=f"feature_{key}")
            row.value = "1" if data[key] else "0"
            db.session.add(row)
    db.session.commit()
    return get()


def off_response(name):
    return jsonify(error=OFF[name], feature_off=name), 403


def required(name):
    """Rotta disponibile solo se la funzione è accesa."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not on(name):
                return off_response(name)
            return fn(*args, **kwargs)
        return wrapper
    return decorator
