"""Controllo delle giocate in attesa che oggi non sarebbero più permesse (fatte prima che la regola esistesse).

Cerca: la stessa scommessa giocata da sola e dentro una multipla, due scommesse sul risultato della stessa partita
nella stessa multipla, due scommesse dello stesso tipo sullo stesso giocatore nella stessa multipla, troppe scommesse
in una multipla. Mostra l'elenco; con apply() annulla quelle che si possono ancora annullare (partita non iniziata),
restituisce i punti e avvisa chi le aveva fatte, che può rifarle. Quelle già in corso si segnalano e basta."""
from collections import defaultdict

from flask import current_app

from . import ledger
from .models import Bet, Multiple, MultipleLeg, User, db

RESULT_TEMPLATES = {"win", "win_3_0", "win_3_1", "win_3_2", "tie_break", "set_min_1", "win_set_1"}


def _multiple_label(m):
    return f"multipla da {len(m.legs)} scommesse"


def _multiple_open(m):
    return all(leg.option.match.accepting_bets for leg in m.legs)


def _single_open(b):
    return b.option.match.accepting_bets


def find(matches=None):
    """Elenco dei problemi: ognuno dice quale giocata annullare (quella fatta dopo, se si può) e perché.
    matches: se dato, solo le giocate di quelle partite (id)."""
    cfg = current_app.config
    singles = Bet.query.filter(Bet.status == "pending").all()
    multiples = Multiple.query.filter(Multiple.status == "pending").all()
    if matches is not None:
        singles = [b for b in singles if b.option.match_id in matches]
        multiples = [m for m in multiples if any(leg.option.match_id in matches for leg in m.legs)]
    problems = []

    # 1) regole interne di una multipla
    for m in multiples:
        opts = [leg.option for leg in m.legs]
        why = None
        results = [o.match_id for o in opts if o.template in RESULT_TEMPLATES]
        pairs = [(o.template, o.player_id) for o in opts if o.player_id]
        if len(m.legs) > cfg["MULTIPLE_MAX_LEGS"]:
            why = f"ha {len(m.legs)} scommesse, il massimo è {cfg['MULTIPLE_MAX_LEGS']}"
        elif len({o.id for o in opts}) != len(opts):
            why = "contiene due volte la stessa scommessa"
        elif len(results) != len(set(results)):
            why = "ha due scommesse sul risultato della stessa partita"
        elif len(pairs) != len(set(pairs)):
            why = "ha due scommesse dello stesso tipo sullo stesso giocatore"
        if why:
            problems.append({"kind": "multiple", "id": m.id, "user_id": m.user_id, "stake": m.stake,
                             "label": _multiple_label(m), "why": why, "open": _multiple_open(m)})

    # 2) la stessa scommessa da sola e in una multipla: si annulla quella giocata dopo
    by_option = defaultdict(list)
    for m in multiples:
        for leg in m.legs:
            by_option[(m.user_id, leg.option_id)].append(m)
    flagged = {(p["kind"], p["id"]) for p in problems}
    for b in singles:
        for m in by_option.get((b.user_id, b.option_id), []):
            if ("multiple", m.id) in flagged or ("single", b.id) in flagged:
                continue
            later_is_multiple = m.created_at >= b.created_at
            first, second = (("single", b), ("multiple", m)) if later_is_multiple else (("multiple", m), ("single", b))
            open_flags = {"single": _single_open(b), "multiple": _multiple_open(m)}
            # si annulla la giocata fatta dopo; se non si può più, l'altra (se si può)
            pick = second if open_flags[second[0]] else first
            kind, play = pick
            if not open_flags[kind]:
                kind, play = second
            why = (f"«{b.option.label}» è giocata anche da sola ({b.stake} pt) e dentro una multipla da "
                   f"{len(m.legs)} scommesse ({m.stake} pt)")
            problems.append({"kind": kind, "id": play.id, "user_id": play.user_id, "stake": play.stake,
                             "label": f"{play.option.label}" if kind == "single" else _multiple_label(play),
                             "why": why, "open": open_flags[kind]})
            flagged.add((kind, play.id))
    for p in problems:
        user = db.session.get(User, p["user_id"])
        p["user"] = user.name if user else "?"
    return problems


def apply(problems, notify=True):
    """Annulla le giocate ancora annullabili tra quelle trovate: punti restituiti e avviso a chi le aveva fatte.
    Restituisce (annullate, da gestire a mano)."""
    done, manual = [], []
    refunded = defaultdict(list)
    for p in problems:
        if not p["open"]:
            manual.append(p)
            continue
        user = db.session.get(User, p["user_id"])
        if p["kind"] == "single":
            play = db.session.get(Bet, p["id"])
        else:
            play = db.session.get(Multiple, p["id"])
        if not play or play.status != "pending" or not user:
            continue
        ledger.move(user, play.stake, "refund", f"Giocata annullata dall'app: {p['label']} (rifalla)"[:200])
        db.session.delete(play)
        done.append(p)
        refunded[user.id].append(p)
    db.session.commit()
    if notify:
        from . import push
        for uid, items in refunded.items():
            what = items[0]["label"] if len(items) == 1 else f"{len(items)} giocate"
            push.send([uid], "Giocata annullata", f"Abbiamo annullato «{what}» perché era già in un'altra tua giocata. "
                      "I punti sono tornati: puoi rifarla.", "/scommesse")
    return done, manual
