"""Informativa privacy e diritti sui dati.

L'informativa non è un testo fisso: i servizi esterni (posta, notifiche, intelligenza artificiale) compaiono solo se
sono davvero accesi in .env, così quello che l'app dichiara è quello che l'app fa. Chi gestisce l'app compila in .env
PRIVACY_NAME, PRIVACY_EMAIL (e, se vuole, PRIVACY_ADDRESS e PRIVACY_HOSTING).

Aggiornare PRIVACY_VERSION quando cambia cosa si raccoglie: chi si registra accetta una versione precisa."""
from flask import current_app

from . import mailer, push
from .models import (Bet, Feedback, Multiple, Pack, Prediction, Proposal, PushSubscription, Trade, Transaction, UserSticker)

PRIVACY_VERSION = "1"


def facts():
    """Quello che l'informativa dichiara, ricavato dalla configurazione."""
    c = current_app.config
    processors = [{"name": c.get("PRIVACY_HOSTING") or "Il fornitore del server dell'app",
                   "what": "tutti i dati dell'app (sono salvati sul suo server)", "why": "far funzionare l'app"}]
    if mailer.enabled_for_users():
        processors.append({"name": "Il servizio di posta usato dall'app",
                           "what": "la tua email (per il link di nuova password) e, se usi «Segnala un problema», nome, email e testo",
                           "why": "mandarti il link per cambiare la password e far arrivare le segnalazioni a chi gestisce l'app"})
    if push.enabled():
        processors.append({"name": "I servizi di notifica del browser (Google, Apple, Mozilla, Microsoft)",
                           "what": "un codice del tuo dispositivo e il testo della notifica", "why": "mandarti le notifiche"})
    if c.get("ANTHROPIC_API_KEY"):
        processors.append({"name": "Anthropic (intelligenza artificiale)",
                           "what": "nomi, numeri e ruoli dei giocatori della rosa, le loro statistiche, i risultati delle partite e il testo "
                                   "delle giocate che gli utenti propongono e le foto che l'admin carica (per controllare che siano adatte); mai email, password o dati dell'account",
                           "why": "preparare le scommesse e valutare le giocate proposte"})
    return {"version": PRIVACY_VERSION, "name": c.get("PRIVACY_NAME") or "", "email": c.get("PRIVACY_EMAIL") or "",
            "address": c.get("PRIVACY_ADDRESS") or "", "configured": bool(c.get("PRIVACY_NAME") and c.get("PRIVACY_EMAIL")),
            "processors": processors, "reset": bool(mailer.enabled_for_users() and c.get("PUBLIC_URL")), "ai": bool(c.get("ANTHROPIC_API_KEY"))}


def export_account(user):
    """Tutti i dati personali di un utente (diritto di accesso e portabilità), in formato leggibile."""
    bets = Bet.query.filter_by(user_id=user.id).all()
    return {
        "account": {"email": user.email, "nome": user.name, "creato": user.created_at.isoformat() + "Z",
                    "informativa_accettata": user.privacy_accepted_at.isoformat() + "Z" if user.privacy_accepted_at else None,
                    "versione_informativa": user.privacy_version, "punti": user.balance},
        "dispositivi_con_notifiche": PushSubscription.query.filter_by(user_id=user.id).count(),
        "giocate": [{"scommessa": b.option.label, "puntata": b.stake, "quota": b.odds, "esito": b.status,
                     "vincita": b.payout, "data": b.created_at.isoformat() + "Z"} for b in bets],
        "multiple": [{"puntata": x.stake, "esito": x.status, "scommesse": [leg.option.label for leg in x.legs]}
                     for x in Multiple.query.filter_by(user_id=user.id)],
        "pronostici": [{"partita": p.match_id, "risultato": f"{p.sets_won}-{p.sets_lost}"} for p in Prediction.query.filter_by(user_id=user.id)],
        "proposte": [{"testo": p.text} for p in Proposal.query.filter_by(user_id=user.id)],
        "movimenti_punti": [{"importo": t.amount, "tipo": t.kind, "nota": t.note, "data": t.created_at.isoformat() + "Z"}
                            for t in Transaction.query.filter_by(user_id=user.id).order_by(Transaction.id)],
        "bustine": Pack.query.filter_by(user_id=user.id).count(),
        "figurine": sum(s.count for s in UserSticker.query.filter_by(user_id=user.id)),
        "scambi": Trade.query.filter((Trade.from_user_id == user.id) | (Trade.to_user_id == user.id)).count(),
        "segnalazioni": [{"tipo": f.kind, "testo": f.text, "pagina": f.page, "data": f.created_at.isoformat() + "Z"}
                         for f in Feedback.query.filter_by(user_id=user.id)],
    }
