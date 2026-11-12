"""Funzioni dell'app che l'admin accende o spegne: scommesse, scout e campetto con le direzioni d'attacco.
Con tutto spento restano rosa, partite e statistiche inserite a mano."""
from functools import wraps

from flask import jsonify

from .models import Setting, db

DEFAULTS = {"bets": True, "scout": True, "court": False, "stickers": True,
            # cosa mostra lo scout (si alleggerisce togliendo quello che non si segna)
            "scout_positions": True, "scout_rally": True, "scout_quality": False, "scout_rec": False, "scout_def": False,
            "scout_opp": False}
# parti dello scout che si accendono una per una; la base (punto noi/loro e chi, formazione, cambi, timeout,
# cartellini) c'è sempre
SCOUT_PARTS = ("court", "scout_positions", "scout_rally", "scout_quality", "scout_rec", "scout_def", "scout_opp")
OFF = {"bets": "Le scommesse non sono attive in questa squadra",
       "scout": "Lo scout non è attivo in questa squadra",
       "court": "Il campetto con le direzioni non è attivo in questa squadra",
       "stickers": "Le figurine non sono attive in questa squadra",
       "scout_rally": "Le azioni in campo non sono attive nello scout",
       "scout_quality": "La qualità di attacchi e battute non è attiva nello scout",
       "scout_rec": "La ricezione non è attiva nello scout",
       "scout_def": "La difesa non è attiva nello scout",
       "scout_opp": "La formazione degli avversari non è attiva nello scout",
       "scout_positions": "Le posizioni e le rotazioni non sono attive nello scout"}


def get():
    saved = {s.key.removeprefix("feature_"): s.value == "1"
             for s in Setting.query.filter(Setting.key.like("feature_%"))}
    out = {k: saved.get(k, v) for k, v in DEFAULTS.items()}
    for key in SCOUT_PARTS:  # vivono dentro lo scout: spento lo scout, spente anche loro
        out[key] = out[key] and out["scout"]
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
