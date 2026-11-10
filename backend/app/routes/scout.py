"""Scout live: chi è abilitato registra punto per punto, formazioni e cambi.

Ogni tocco è un evento (vedi livescore.py); punteggio, set e tabellino si ricalcolano dagli eventi.
"""
from datetime import timedelta

from flask import Blueprint, g, jsonify, request

from .. import livescore, report
from ..livescore import CARDS
from ..auth import scorer_required
from ..models import Match, Player, ScoutEvent, db, iso, utcnow

bp = Blueprint("scout", __name__)

POINT_LABELS = {
    "attack": "attacco", "ace": "ace", "block": "muro", "opp_error": "errore loro", "unknown": "",
    "serve_error": "errore in battuta", "attack_error": "errore in attacco", "other_error": "errore nostro",
    "blocked": "murata presa",
    "opp_point": "",
}


def _scoutable(match):
    if match.status not in ("open", "locked"):
        raise ValueError("Questa partita non si può scoutare")
    if match.accepting_bets:
        raise ValueError("La partita non è ancora iniziata: lo scout si apre all'orario d'inizio")


def _describe(e, names):
    who = names.get(e.player_id, "")
    if e.kind == "lineup":
        return f"Set {e.set_no}: formazione iniziale"
    if e.kind == "sub":
        return f"Cambio: entra {who}, esce {names.get(e.player_out_id, '')}"
    if e.kind == "timeout":
        if e.detail == "them":
            return "Timeout avversari"
        return f"Timeout nostro · {who or 'capitano'}" if e.detail == "player" else "Timeout nostro · allenatore"
    if e.kind == "rally":
        return f"{'Attacco' if e.detail == 'attack' else 'Battuta'} in campo · {who}"
    if e.kind == "card":
        card = CARDS.get(e.detail or "yellow")
        extra = " (punto agli avversari)" if e.detail == "red" else ""
        return f"{card.capitalize()} a {who}{extra}"
    side = "Punto noi" if e.kind == "point_us" else "Punto loro"
    extra = " · ".join(x for x in (POINT_LABELS.get(e.detail, ""), who) if x)
    return f"{side}{' · ' + extra if extra else ''}"


def _state(match, state=None):
    events = livescore.events_of(match)
    state = state or livescore.replay(events)
    roster = Player.query.filter((Player.active.is_(True)) | (Player.id.in_(state["stats"].keys())))
    roster = roster.order_by(Player.number, Player.name).all()
    names = {p.id: p.name for p in roster}
    # formazione proposta per il prossimo set: l'ultima usata, o i titolari indicati dall'admin
    last_lineup = next((e.players for e in reversed(events) if e.kind == "lineup"), None)
    if last_lineup:
        suggested = {"court": state["court"] or last_lineup["court"], "libero": last_lineup.get("libero", [])}
    else:
        starters = [p for p in roster if p.usage == "titolare" and p.role != "A"]
        suggested = {"court": [p.id for p in starters if p.role != "L"][:6],
                     "libero": [p.id for p in starters if p.role == "L"][:1]}

    blank = {"points": 0, "aces": 0, "blocks": 0, "serve_errors": 0, "attack_errors": 0, "blocked": 0, "other_errors": 0,
             "attacks_in_play": 0, "serves_in_play": 0, "yellow_card": False, "red_card": False}
    players = []
    for p in roster:
        s = state["stats"].get(p.id)
        players.append({**p.to_dict(), "stat": {k: s[k] for k in blank} if s else blank,
                        "sets_played": len(s["sets"]) if s else 0})

    last = events[-1] if events else None
    other = None
    if last and last.user_id != g.user.id and last.created_at > utcnow() - timedelta(minutes=2):
        other = last.user.name if last.user else None
    us = sum(a for a, _ in state["sets"])
    them = sum(b for _, b in state["sets"])
    return {
        "match": match.to_dict(),
        "players": players,
        "sets": state["sets"],
        "current_set": state["current_set"],
        "sets_won": state["sets_won"],
        "sets_lost": state["sets_lost"],
        "finished": state["finished"],
        "court": state["court"],
        "libero": state["libero"],
        "has_lineup": state["has_lineup"],
        "suggested_lineup": suggested,
        "totals": {"us": us, "them": them},
        "set_subs": state["set_subs"],
        "set_timeouts": state["set_timeouts"],
        "set_opp_timeouts": state["set_opp_timeouts"],
        "subs": state["subs"],
        "timeouts": state["timeouts"],
        "coach": next((p.name for p in roster if p.role == "A"), None),
        "log": [{"id": e.id, "text": _describe(e, names), "at": iso(e.created_at)} for e in events[-8:]][::-1],
        "other_scorer": other,
        # PDF delle statistiche (parziale finché la partita non è finita)
        "report_url": report.report_path(match) if report.available(match) else None,
    }


@bp.get("/matches")
@scorer_required
def matches():
    rows = Match.query.filter(Match.status.in_(("open", "locked"))).order_by(Match.starts_at).all()
    return jsonify(matches=[{**m.to_dict(), "can_scout": not m.accepting_bets,
                             "scouted": ScoutEvent.query.filter_by(match_id=m.id).count()} for m in rows])


@bp.get("/matches/<int:match_id>")
@scorer_required
def detail(match_id):
    match = db.get_or_404(Match, match_id)
    _scoutable(match)
    return jsonify(_state(match))


def _commit(match, state):
    if match.status == "open":  # il primo dato inserito chiude comunque le scommesse
        match.status = "locked"
    db.session.commit()
    return jsonify(_state(match, state))


@bp.post("/matches/<int:match_id>/events")
@scorer_required
def add_event(match_id):
    match = db.get_or_404(Match, match_id)
    _scoutable(match)
    state = livescore.add_event(match, g.user, request.get_json(silent=True) or {})
    return _commit(match, state)


@bp.delete("/matches/<int:match_id>/events/last")
@scorer_required
def undo(match_id):
    match = db.get_or_404(Match, match_id)
    _scoutable(match)
    return _commit(match, livescore.undo_last(match))
