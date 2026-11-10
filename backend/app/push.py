"""Notifiche push sul telefono (Web Push, gratis): nuova giornata, promemoria prima della chiusura per chi non
ha ancora giocato, risultato personale a giornata chiusa. Senza chiavi VAPID in .env non parte niente."""
import base64
import json
from datetime import timedelta
from zoneinfo import ZoneInfo

from flask import current_app

from .models import Bet, BetOption, Match, PushSubscription, User, db, utcnow

ROME = ZoneInfo("Europe/Rome")
REMIND_BEFORE = timedelta(hours=3)  # promemoria quando mancano meno di 3 ore alla chiusura
_last_check = None


def new_keys():
    """Coppia di chiavi VAPID come righe da aggiungere a .env."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    key = ec.generate_private_key(ec.SECP256R1())
    b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()
    private = b64(key.private_numbers().private_value.to_bytes(32, "big"))
    public = b64(key.public_key().public_bytes(serialization.Encoding.X962,
                                               serialization.PublicFormat.UncompressedPoint))
    return f"VAPID_PUBLIC_KEY={public}\nVAPID_PRIVATE_KEY={private}"


def enabled():
    cfg = current_app.config
    return bool(cfg["VAPID_PUBLIC_KEY"] and cfg["VAPID_PRIVATE_KEY"])


def _subject():
    admins = current_app.config["ADMIN_EMAILS"]
    return f"mailto:{admins[0]}" if admins else current_app.config["VAPID_SUBJECT"]


def send(user_ids, title, body, url="/"):
    """Manda una notifica a questi utenti (None = tutti). Le iscrizioni scadute vengono tolte.
    Restituisce quante notifiche sono partite."""
    if not enabled():
        return 0
    from pywebpush import WebPushException, webpush

    query = PushSubscription.query
    if user_ids is not None:
        if not user_ids:
            return 0
        query = query.filter(PushSubscription.user_id.in_(list(user_ids)))
    sent = 0
    payload = json.dumps({"title": title, "body": body, "url": url})
    for sub in query.all():
        try:
            webpush({"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}}, data=payload,
                    vapid_private_key=current_app.config["VAPID_PRIVATE_KEY"], vapid_claims={"sub": _subject()},
                    timeout=5, ttl=24 * 3600)
            sent += 1
        except WebPushException as e:
            if e.response is not None and e.response.status_code in (404, 410):
                db.session.delete(sub)  # telefono che ha tolto il permesso o disinstallato l'app
            else:
                current_app.logger.warning("Notifica non inviata: %s", e)
        except Exception as e:  # rete giù o simili: la notifica è un extra, non deve rompere nulla
            current_app.logger.warning("Notifica non inviata: %s", e)
    db.session.commit()
    return sent


def _when(dt):
    local = dt.replace(tzinfo=ZoneInfo("UTC")).astimezone(ROME)
    days = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
    return f"{days[local.weekday()]} alle {local:%H:%M}"


def _safe(fn):
    """Le notifiche sono un extra: un errore qui non deve mai bloccare pubblicazione o chiusura della giornata."""
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception:
            current_app.logger.exception("Notifiche non inviate")
            db.session.rollback()
    wrapper.__name__ = fn.__name__
    return wrapper


@_safe
def match_published(match):
    team = current_app.config["TEAM_NAME"]
    vs = "vs" if match.home else "@"
    from . import features

    if features.on("bets"):
        body = f"{len(match.options)} scommesse aperte fino a {_when(match.starts_at)}. Fai il tuo pronostico!"
    else:
        body = f"Si gioca {_when(match.starts_at)}."
    send(None, f"🏐 Nuova giornata: {team} {vs} {match.opponent.name}", body, f"/partite/{match.id}")


@_safe
def match_settled(match):
    """A ognuno il suo risultato della giornata e la sua posizione."""
    from . import features
    from .settlement import pending_stakes
    from .stats import _day_nets, _ranks

    if not features.on("bets"):  # senza scommesse: solo il risultato, uguale per tutti
        send(None, f"🏁 Finita {match.sets_won}-{match.sets_lost} contro {match.opponent.name}",
             "Guarda il riepilogo della partita.", f"/partite/{match.id}")
        return
    nets = _day_nets(match)
    pending = pending_stakes()
    totals = {u.id: u.balance + (pending.get(u.id) or 0) for u in User.query}
    ranks = _ranks(totals)
    result = f"{match.sets_won}-{match.sets_lost}"
    for uid, rank in ranks.items():
        net = nets.get(uid)
        if net is None:
            line = "Non avevi giocato"
        elif net >= 0:
            line = f"Hai guadagnato {net} punti"
        else:
            line = f"Hai perso {-net} punti"
        send([uid], f"🏁 Finita {result} contro {match.opponent.name}",
             f"{line}. Sei {rank}° in classifica.", f"/partite/{match.id}")


def remind_closing():
    """Promemoria per chi non ha ancora giocato su una partita che chiude tra poco (una volta per partita)."""
    from . import features

    if not features.on("bets"):
        return 0
    now = utcnow()
    due = Match.query.filter(Match.status == "open", Match.reminded_at.is_(None),
                             Match.starts_at > now, Match.starts_at <= now + REMIND_BEFORE).all()
    for match in due:
        played = {uid for (uid,) in db.session.query(Bet.user_id).join(BetOption, Bet.option_id == BetOption.id)
                  .filter(BetOption.match_id == match.id)}
        missing = [u.id for u in User.query if u.id not in played]
        match.reminded_at = now
        db.session.commit()
        local = match.starts_at.replace(tzinfo=ZoneInfo("UTC")).astimezone(ROME)
        send(missing, f"⏰ Ultime ore per scommettere su {match.opponent.name}",
             f"Si chiude alle {local:%H:%M} e non hai ancora giocato.", f"/partite/{match.id}")
    return len(due)


def maybe_remind():
    """Chiamata a ogni richiesta, ma controlla al massimo ogni 5 minuti: così i promemoria partono anche
    senza un'attività programmata sul server."""
    global _last_check
    if not enabled():
        return
    now = utcnow()
    if _last_check and now - _last_check < timedelta(minutes=5):
        return
    _last_check = now
    try:
        remind_closing()
    except Exception:
        current_app.logger.exception("Promemoria non inviati")
        db.session.rollback()
