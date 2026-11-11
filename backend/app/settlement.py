"""Esito delle scommesse a fine partita e accredito dei punti."""
from . import ledger
from .generator import TEMPLATES
from .livescore import set_target, validate_set_scores
from flask import current_app

from .models import Bet, Multiple, MultipleLeg, Player, PlayerStat, Prediction, User, db, utcnow


def evaluate(option, match, stats):
    """Esito automatico di una scommessa dato il referto. stats: {player_id: PlayerStat}."""
    t = option.template
    if t == "custom":
        return "pending"  # le scommesse scritte a mano le decide l'admin
    won, lost = match.sets_won, match.sets_lost
    if t == "win":
        return _bool(won == 3)
    if t == "win_3_0":
        return _bool((won, lost) == (3, 0))
    if t == "win_3_1":
        return _bool((won, lost) == (3, 1))
    if t == "win_3_2":
        return _bool((won, lost) == (3, 2))
    if t == "tie_break":
        return _bool(won + lost == 5)
    if t == "set_min_1":
        return _bool(won >= 1)
    if t in ("win_set_1", "team_points_min", "opp_points_max", "deuce_set"):
        scores = match.set_scores
        if len(scores) != won + lost:
            return "pending"  # senza i punti dei set decide l'admin
        if t == "win_set_1":
            return _bool(scores[0][0] > scores[0][1])
        if t == "team_points_min":
            return _bool(sum(a for a, _ in scores) >= option.threshold)
        if t == "opp_points_max":
            return _bool(sum(b for _, b in scores) <= option.threshold)
        return _bool(any(max(a, b) > set_target(i) for i, (a, b) in enumerate(scores, 1)))
    if t.startswith("coach_"):
        value = match.subs if "_subs_" in t else match.timeouts
        if value is None:
            return "pending"  # non registrati: decide l'admin
        return _bool(value >= option.threshold if t.endswith("_min") else value <= option.threshold)
    if t == "team_serve_errors_max":
        return _bool(sum(s.serve_errors for s in stats.values() if s.played) <= option.threshold)
    if t == "team_aces_min":
        return _bool(sum(s.aces for s in stats.values() if s.played) >= option.threshold)
    if t == "team_blocks_min":
        return _bool(sum(s.blocks for s in stats.values() if s.played) >= option.threshold)

    s = stats.get(option.player_id)
    played = bool(s and s.played)
    if t == "plays":
        return _bool(played)
    if t == "yellow_card":
        return _bool(played and s.yellow_card)
    if t == "top_scorer":
        best = max((x.points for x in stats.values() if x.played), default=0)
        return _bool(played and best > 0 and s.points == best)
    tpl = TEMPLATES.get(t)
    if tpl and tpl["kind"] == "min":
        return _bool(played and getattr(s, tpl["stat"]) >= option.threshold)
    if tpl and tpl["kind"] == "max":
        # se non entra la scommessa è nulla e la puntata torna indietro
        return _bool(getattr(s, tpl["stat"]) <= option.threshold) if played else "void"
    return "pending"


def _bool(value):
    return "won" if value else "lost"


def is_final(sets_won, sets_lost):
    return (sets_won == 3 and 0 <= sets_lost <= 2) or (sets_lost == 3 and 0 <= sets_won <= 2)


def set_score(match, sets_won, sets_lost, final=True):
    """Punteggio in set. final=False accetta anche un parziale (scout live, es. 1-0)."""
    if final and not is_final(sets_won, sets_lost):
        raise ValueError("Risultato non valido: una squadra deve vincere 3 set")
    if not (0 <= sets_won <= 3 and 0 <= sets_lost <= 3) or sets_won == sets_lost == 3:
        raise ValueError("Punteggio in set non valido")
    match.sets_won, match.sets_lost = sets_won, sets_lost


def save_result(match, sets_won, sets_lost, rows, set_scores=None):
    """Salva punteggio e referto (sovrascrive quello precedente). rows: lista di dict per giocatore.
    set_scores (facoltativo): punti di ogni set, [[noi, loro], ...]."""
    set_score(match, sets_won, sets_lost)
    if set_scores:
        if validate_set_scores(set_scores) != (sets_won, sets_lost):
            raise ValueError("I punti dei set non tornano con il risultato")
        match.set_scores = [[int(a), int(b)] for a, b in set_scores]
    else:
        match.set_scores = []
    existing = {s.player_id: s for s in match.stats}
    for row in rows:
        pid = int(row["player_id"])
        if not db.session.get(Player, pid):
            raise ValueError(f"Giocatore {pid} inesistente")
        stat = existing.get(pid) or PlayerStat(match_id=match.id, player_id=pid)
        stat.played = bool(row.get("played"))
        for field in ("points", "aces", "blocks", "serve_errors"):
            value = int(row.get(field) or 0)
            if value < 0:
                raise ValueError("Le statistiche non possono essere negative")
            setattr(stat, field, value if stat.played else 0)
        # numeri che di solito arrivano dallo scout: si scrivono a mano solo se il referto li manda
        if "sets_played" in row and row.get("sets_played") not in (None, ""):
            sets = int(row.get("sets_played") or 0)
            if not 0 <= sets <= 5:
                raise ValueError("I set giocati vanno da 0 a 5")
            stat.sets_played = sets if stat.played else 0
        for field in ("attack_errors", "other_errors", "blocked", "attacks_in_play", "serves_in_play"):
            if field in row:
                value = int(row.get(field) or 0)
                if value < 0:
                    raise ValueError("Le statistiche non possono essere negative")
                setattr(stat, field, value if stat.played else 0)
        # nuovo referto: si scrivono gli attacchi punto e i punti totali si calcolano (attacco + ace + muri)
        if "attack" in row:
            attack = int(row.get("attack") or 0)
            if attack < 0:
                raise ValueError("Le statistiche non possono essere negative")
            stat.points = attack + stat.aces + stat.blocks if stat.played else 0
        # ricezione e difesa scritte a mano: si aggiornano solo le chiavi mandate, il resto (dallo scout) resta
        if isinstance(row.get("extra"), dict):
            import json
            extra = json.loads(stat.extra_json) if stat.extra_json else {}
            for key, value in row["extra"].items():
                if key.split("_")[0] in ("rec", "def", "att", "srv") and key.split("_")[-1] in ("pp", "p", "m", "err", "cov"):
                    v = int(value or 0)
                    if v < 0:
                        raise ValueError("Le statistiche non possono essere negative")
                    extra[key] = v if stat.played else 0
            stat.extra_json = json.dumps({k: v for k, v in extra.items() if v}) or None
        if stat.played and stat.points < stat.aces + stat.blocks:
            raise ValueError(f"{stat.player.name if stat.player else pid}: i punti includono ace e muri")
        stat.yellow_card = bool(row.get("yellow_card")) and stat.played
        stat.red_card = bool(row.get("red_card")) and stat.played
        if pid not in existing:
            match.stats.append(stat)
            existing[pid] = stat
    db.session.flush()


def preview(match):
    stats = {s.player_id: s for s in match.stats}
    return {o.id: evaluate(o, match, stats) for o in match.options}


def settle(match, overrides, bonus):
    """Chiude la partita: esiti (calcolati o forzati dall'admin), vincite, bonus a tutti."""
    if match.status not in ("open", "locked"):
        raise ValueError("Si possono chiudere solo partite pubblicate")
    if match.sets_won is None or not is_final(match.sets_won, match.sets_lost):
        raise ValueError("Inserisci prima il risultato finale (una squadra a 3 set)")
    outcomes = preview(match)
    for oid, outcome in (overrides or {}).items():
        if int(oid) in outcomes and outcome in ("won", "lost", "void"):
            outcomes[int(oid)] = outcome
    undecided = [o.label for o in match.options if outcomes[o.id] == "pending"]
    if undecided:
        raise ValueError("Esito mancante per: " + "; ".join(undecided))

    label = f"vs {match.opponent.name}"
    for option in match.options:
        option.outcome = outcomes[option.id]
        for bet in option.bets:
            bet.status = option.outcome
            if option.outcome == "won":
                bet.payout = bet.potential_win
                ledger.move(bet.user, bet.payout, "payout", f"Vinta: {option.label}")
            elif option.outcome == "void":
                bet.payout = bet.stake
                ledger.move(bet.user, bet.stake, "refund", f"Annullata: {option.label}")
    resolve_multiples(match.options)
    prize = current_app.config["PREDICTION_PRIZE"]
    for p in Prediction.query.filter_by(match_id=match.id):
        p.correct = (p.sets_won, p.sets_lost) == (match.sets_won, match.sets_lost)
        if p.correct and prize:
            ledger.move(p.user, prize, "prize", f"Pronostico esatto {match.sets_won}-{match.sets_lost} {label}")
    if bonus:
        # solo a chi ha partecipato (giocata, multipla o pronostico): chi non gioca non sale in classifica
        for user in User.query.filter(User.id.in_(participants(match))):
            ledger.move(user, bonus, "bonus", f"Bonus giornata {label}")
    match.status = "settled"
    match.settled_at = utcnow()
    from . import features, stickers
    if features.on("stickers"):
        stickers.grant_for_wins(match)  # una bustina di figurine per ogni giocata vinta


def _multiple_result(m):
    """Esito e vincita di una multipla dai suoi esiti, come in resolve_multiples."""
    statuses = [leg.status for leg in m.legs]
    if "lost" in statuses:
        return "lost", 0
    if "pending" in statuses:
        return "pending", 0
    if all(st == "void" for st in statuses):
        return "void", m.stake
    odds = 1.0
    for leg in m.legs:
        if leg.status == "won":
            odds *= leg.odds
    return "won", round(m.stake * odds)


def resettle(match, overrides):
    """Referto corretto dopo la chiusura: si ricalcolano gli esiti e si sistemano i punti, solo la differenza.
    Chi aveva vinto e ora perde restituisce la vincita, chi ora vince la riceve; lo stesso per multiple e
    pronostici. Il bonus di giornata non cambia (chi ha partecipato resta lo stesso). Restituisce i cambiamenti."""
    if match.status != "settled":
        raise ValueError("Si ricalcolano solo le giornate già chiuse")
    if match.sets_won is None or not is_final(match.sets_won, match.sets_lost):
        raise ValueError("Il risultato deve essere finale (una squadra a 3 set)")
    computed = preview(match)
    outcomes = {}
    for o in match.options:
        # le scommesse decise a mano (per esempio quelle scritte dall'admin) restano come erano
        outcomes[o.id] = computed[o.id] if computed[o.id] != "pending" else o.outcome
    for oid, outcome in (overrides or {}).items():
        if int(oid) in outcomes and outcome in ("won", "lost", "void"):
            outcomes[int(oid)] = outcome
    undecided = [o.label for o in match.options if outcomes[o.id] == "pending"]
    if undecided:
        raise ValueError("Esito mancante per: " + "; ".join(undecided))

    changes = {"options": 0, "moved": 0}
    note = f"Correzione referto vs {match.opponent.name}"
    for option in match.options:
        new = outcomes[option.id]
        if new == option.outcome:
            continue
        changes["options"] += 1
        option.outcome = new
        for bet in option.bets:
            payout = bet.potential_win if new == "won" else bet.stake if new == "void" else 0
            delta = payout - (bet.payout or 0)
            bet.status, bet.payout = new, payout
            if delta:
                ledger.move(bet.user, delta, "correction", f"{note}: {option.label}")
                changes["moved"] += 1
        for leg in MultipleLeg.query.filter_by(option_id=option.id):
            leg.status = new
            m = leg.multiple
            status, payout = _multiple_result(m)
            delta = payout - (m.payout or 0 if m.status != "pending" else 0)
            m.status, m.payout = status, payout
            if delta:
                ledger.move(m.user, delta, "correction", f"{note}: multipla da {len(m.legs)}")
                changes["moved"] += 1
    prize = current_app.config["PREDICTION_PRIZE"]
    for p in Prediction.query.filter_by(match_id=match.id):
        correct = (p.sets_won, p.sets_lost) == (match.sets_won, match.sets_lost)
        if correct != bool(p.correct) and prize:
            ledger.move(p.user, prize if correct else -prize, "correction", f"{note}: pronostico {p.sets_won}-{p.sets_lost}")
            changes["moved"] += 1
        p.correct = correct
    return changes


def participants(match):
    """Chi ha partecipato alla giornata: una giocata, una multipla con una scommessa della partita o il pronostico."""
    ids = {b.user_id for o in match.options for b in o.bets}
    option_ids = [o.id for o in match.options]
    if option_ids:
        ids |= {m.user_id for m in Multiple.query.join(MultipleLeg).filter(MultipleLeg.option_id.in_(option_ids))}
    ids |= {p.user_id for p in Prediction.query.filter_by(match_id=match.id)}
    return ids


def cancel(match):
    """Partita annullata (rinviata, ecc.): tutte le puntate vengono restituite."""
    if match.status in ("settled", "cancelled"):
        raise ValueError("Partita già chiusa")
    for option in match.options:
        option.outcome = "void"
        for bet in option.bets:
            if bet.status == "pending":
                bet.status, bet.payout = "void", bet.stake
                ledger.move(bet.user, bet.stake, "refund", f"Partita annullata: {option.label}")
    resolve_multiples(match.options)
    match.status = "cancelled"


def resolve_multiples(options):
    """Riporta l'esito delle scommesse sulle multiple che le contengono e chiude quelle decise:
    persa se una è persa; altrimenti, a esiti tutti noti, vinta con le quote delle scommesse vinte
    (quelle nulle contano 1), o rimborsata se sono tutte nulle."""
    ids = [o.id for o in options]
    if not ids:
        return
    outcome = {o.id: o.outcome for o in options}
    touched = set()
    for leg in MultipleLeg.query.filter(MultipleLeg.option_id.in_(ids)):
        if leg.status == "pending" and outcome[leg.option_id] != "pending":
            leg.status = outcome[leg.option_id]
            touched.add(leg.multiple)
    for m in touched:
        if m.status != "pending":
            continue
        statuses = [leg.status for leg in m.legs]
        if "lost" in statuses:
            m.status = "lost"
        elif "pending" not in statuses:
            if all(st == "void" for st in statuses):
                m.status, m.payout = "void", m.stake
                ledger.move(m.user, m.stake, "refund", "Multipla annullata")
            else:
                odds = 1.0
                for leg in m.legs:
                    if leg.status == "won":
                        odds *= leg.odds
                m.status, m.payout = "won", round(m.stake * odds)
                ledger.move(m.user, m.payout, "payout", f"Multipla vinta ({len(m.legs)} scommesse)")


def drop_multiples_with(options, note):
    """Le scommesse stanno per essere cambiate o tolte: le multiple ancora aperte che le contengono vengono
    annullate e la puntata torna indietro."""
    ids = [o.id for o in options]
    if not ids:
        return 0
    multiples = {leg.multiple for leg in MultipleLeg.query.filter(MultipleLeg.option_id.in_(ids))}
    for m in multiples:
        if m.status == "pending":
            ledger.move(m.user, m.stake, "refund", note)
        db.session.delete(m)
    db.session.flush()
    return len(multiples)


def pending_stakes():
    """Puntate ancora in gioco per utente, per la classifica."""
    rows = db.session.query(Bet.user_id, db.func.sum(Bet.stake)).filter(Bet.status == "pending").group_by(Bet.user_id)
    out = dict(rows.all())
    multi = (db.session.query(Multiple.user_id, db.func.sum(Multiple.stake))
             .filter(Multiple.status == "pending").group_by(Multiple.user_id))
    for user_id, stake in multi:
        out[user_id] = (out.get(user_id) or 0) + stake
    return out
