"""Generatore delle scommesse di giornata.

Per ogni partita simula l'incontro alcune migliaia di volte (Monte Carlo) partendo da:
- ruolo, bravura (1-5) e utilizzo (titolare/rotazione/panchina) di ogni giocatore;
- le statistiche reali delle partite già refertate, che pesano sempre di più man mano che crescono;
- la forza dell'avversario (1-5) rispetto alla nostra.

Dalle simulazioni ricava la probabilità di ogni scommessa possibile, scarta quelle quasi
impossibili o scontate, ne pesca un mix vario (evitando quelle uscite di recente) e
trasforma la probabilità in quota.
"""
import math
import random
from collections import Counter, defaultdict

from .models import BetOption, Match, Player, PlayerStat, db

P_MIN, P_MAX = 0.05, 0.90
MARGIN = 0.95  # quota = MARGIN / probabilità
MAX_ODDS = 20.0
SIMULATIONS = 3000
RECENT_MATCHES = 2  # quante giornate passate considerare per non ripetere le stesse scommesse

# Media per set giocato di un giocatore con bravura 3 (prima divisione).
# "attack" sono i punti in attacco: i punti totali sono attacco + ace + muri.
PRIOR = {
    "P": {"attack": 0.35, "aces": 0.25, "blocks": 0.15, "serve_errors": 0.55},
    "O": {"attack": 2.40, "aces": 0.35, "blocks": 0.30, "serve_errors": 0.70},
    "S": {"attack": 1.80, "aces": 0.30, "blocks": 0.20, "serve_errors": 0.60},
    "C": {"attack": 1.10, "aces": 0.20, "blocks": 0.45, "serve_errors": 0.55},
    "L": {"attack": 0.0, "aces": 0.00, "blocks": 0.00, "serve_errors": 0.00},
}
PLAY_PROB = {"titolare": 0.97, "rotazione": 0.70, "panchina": 0.30}
SET_SHARE = {"titolare": 1.0, "rotazione": 0.55, "panchina": 0.30}
START_SHARE = {"titolare": 0.90, "rotazione": 0.25, "panchina": 0.02}  # quota di set in cui parte in campo
CARD_PROB = 0.06
COACH_CARD_PROB = 0.10
# Allenatore, per set: cambi e timeout medi (prima divisione), poi si impara dallo scout
SUBS_PER_SET, TIMEOUTS_PER_SET = 2.0, 1.0
MAX_SUBS, MAX_TIMEOUTS = 6, 2
# Correzione dagli esiti: peso "finto" che tiene il fattore vicino a 1 finché le scommesse chiuse sono poche
CALIBRATION_WEIGHT = 4.0
CALIBRATION_MIN, CALIBRATION_MAX = 0.6, 1.6
HISTORY_WEIGHT = 3  # dopo 3 partite giocate, storico e voto pesano uguale

SCORING_ROLES = "POSC"

# kind: min = "almeno N", max = "al massimo N" (nulla se il giocatore non entra)
TEMPLATES = {
    "points_min": {"scope": "player", "kind": "min", "stat": "points", "roles": SCORING_ROLES, "weight": 3,
                   "label": "{p} fa almeno {n} {unit}", "unit": ("punto", "punti")},
    "aces_min": {"scope": "player", "kind": "min", "stat": "aces", "roles": SCORING_ROLES, "weight": 2,
                 "label": "{p} fa almeno {n} {unit}", "unit": ("ace", "ace")},
    "blocks_min": {"scope": "player", "kind": "min", "stat": "blocks", "roles": SCORING_ROLES, "weight": 2,
                   "label": "{p} fa almeno {n} {unit}", "unit": ("muro punto", "muri punto")},
    "serve_errors_min": {"scope": "player", "kind": "min", "stat": "serve_errors", "roles": SCORING_ROLES,
                         "weight": 1, "family": "serve", "label": "{p} sbaglia almeno {n} {unit}", "unit": ("battuta", "battute")},
    "serve_errors_max": {"scope": "player", "kind": "max", "stat": "serve_errors", "roles": SCORING_ROLES,
                         "weight": 1, "family": "serve", "label": "{p} sbaglia al massimo {n} {unit}",
                         "unit": ("battuta", "battute")},
    "plays": {"scope": "player", "kind": "flag", "roles": "POSCL", "weight": 1, "label": "{p} entra in campo"},
    "yellow_card": {"scope": "player", "kind": "flag", "roles": "POSCLA", "weight": 1,
                    "label": "{p} prende un cartellino giallo"},
    "top_scorer": {"scope": "player", "kind": "flag", "roles": "OSC", "weight": 2,
                   "label": "{p} è il miglior marcatore della squadra"},
    "win": {"scope": "team", "kind": "flag", "weight": 2, "family": "result", "label": "Vinciamo la partita"},
    "win_3_0": {"scope": "team", "kind": "flag", "weight": 1, "family": "result", "label": "Vinciamo 3-0"},
    "win_3_1": {"scope": "team", "kind": "flag", "weight": 1, "family": "result", "label": "Vinciamo 3-1"},
    "win_3_2": {"scope": "team", "kind": "flag", "weight": 1, "family": "result", "label": "Vinciamo 3-2"},
    "tie_break": {"scope": "team", "kind": "flag", "weight": 1, "family": "result", "label": "Si va al tie-break"},
    "set_min_1": {"scope": "team", "kind": "flag", "weight": 1, "family": "result",
                  "label": "Vinciamo almeno un set"},
    "win_set_1": {"scope": "team", "kind": "flag", "weight": 1, "family": "result", "label": "Vinciamo il primo set"},
    "deuce_set": {"scope": "team", "kind": "flag", "weight": 1, "label": "Almeno un set finisce ai vantaggi"},
    "team_points_min": {"scope": "team", "kind": "min", "stat": "our_points", "weight": 2, "family": "points",
                        "label": "Facciamo almeno {n} punti in tutta la partita"},
    "opp_points_max": {"scope": "team", "kind": "max", "stat": "their_points", "weight": 2, "family": "points",
                       "label": "Concediamo al massimo {n} punti agli avversari"},
    "team_serve_errors_max": {"scope": "team", "kind": "max", "stat": "serve_errors", "weight": 1, "family": "serve",
                              "label": "Sbagliamo al massimo {n} battute in tutta la partita"},
    "coach_subs_min": {"scope": "team", "kind": "min", "stat": "subs", "weight": 2, "family": "coach",
                       "label": "{coach} fa almeno {n} cambi"},
    "coach_subs_max": {"scope": "team", "kind": "max", "stat": "subs", "weight": 1, "family": "coach",
                       "label": "{coach} fa al massimo {n} cambi"},
    "coach_timeouts_min": {"scope": "team", "kind": "min", "stat": "timeouts", "weight": 2, "family": "coach",
                           "label": "{coach} chiama almeno {n} timeout"},
    "coach_timeouts_max": {"scope": "team", "kind": "max", "stat": "timeouts", "weight": 1, "family": "coach",
                           "label": "{coach} chiama al massimo {n} timeout"},
    "team_aces_min": {"scope": "team", "kind": "min", "stat": "aces", "weight": 1,
                      "label": "Facciamo almeno {n} ace di squadra"},
    "team_blocks_min": {"scope": "team", "kind": "min", "stat": "blocks", "weight": 1,
                        "label": "Facciamo almeno {n} muri punto di squadra"},
}


def set_win_probability(team_strength, opp_strength, home):
    q = 1 / (1 + math.exp(-0.6 * (team_strength - opp_strength)))
    q += 0.03 if home else -0.03
    return min(0.9, max(0.1, q))


def _poisson(rng, lam):
    if lam <= 0:
        return 0
    if lam > 30:  # approssimazione normale, non serve precisione
        return max(0, round(rng.gauss(lam, math.sqrt(lam))))
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def usage_estimate(player, history):
    """Quanto gioca davvero: parte dal ruolo indicato dall'admin e si sposta verso quello che dice lo scout
    (formazioni e cambi delle partite già giocate). starter = di solito parte in campo."""
    start, court = START_SHARE[player.usage], SET_SHARE[player.usage]
    h = history.get(player.id) or {}
    tracked = h.get("tracked_matches", 0)
    if tracked:
        w = tracked / (tracked + HISTORY_WEIGHT)
        start = w * h["sets_started"] / h["tracked_sets"] + (1 - w) * start
        court = w * h["sets_on_court"] / h["tracked_sets"] + (1 - w) * court
    return {"start_share": round(start, 3), "court_share": round(court, 3), "starter": start >= 0.5,
            "tracked_matches": tracked}


def player_profile(player, history):
    """Medie per set e probabilità di entrare, mescolando voto a mano e statistiche reali."""
    skill_mult = 0.4 + 0.2 * player.skill
    error_mult = 1.3 - 0.1 * player.skill
    prior = PRIOR[player.role]
    rates = {
        "attack": prior["attack"] * skill_mult,
        "aces": prior["aces"] * skill_mult,
        "blocks": prior["blocks"] * skill_mult,
        "serve_errors": prior["serve_errors"] * error_mult,
    }
    play_prob = PLAY_PROB[player.usage]
    usage = usage_estimate(player, history)
    share = usage["court_share"]

    h = history.get(player.id)
    if h and h["matches"]:
        w_play = h["matches"] / (h["matches"] + HISTORY_WEIGHT)
        play_prob = w_play * (h["played"] / h["matches"]) + (1 - w_play) * play_prob
        if h["played"] and h["sets"]:
            w = h["played"] / (h["played"] + HISTORY_WEIGHT)
            # lo storico è già "per set della partita", quindi include la quota di set giocati
            for stat in rates:
                rates[stat] = w * (h[stat] / h["sets"]) + (1 - w) * rates[stat] * share
            share = 1.0
    return {"rates": rates, "play_prob": min(0.99, play_prob), "share": share, "starter": usage["starter"]}


def load_history(exclude_match_id=None):
    rows = (
        db.session.query(PlayerStat, Match)
        .join(Match, PlayerStat.match_id == Match.id)
        .filter(Match.status == "settled")
    )
    history = defaultdict(lambda: {"matches": 0, "played": 0, "sets": 0, "attack": 0, "aces": 0,
                                   "blocks": 0, "serve_errors": 0, "tracked_matches": 0, "tracked_sets": 0,
                                   "sets_started": 0, "sets_on_court": 0})
    rows = [(stat, match) for stat, match in rows if match.id != exclude_match_id]
    # partite in cui lo scout ha segnato le formazioni: lì sappiamo chi è partito e chi è entrato
    tracked = {match.id for stat, match in rows if stat.sets_started}
    for match_id in tracked:
        match = db.session.get(Match, match_id)
        team_sets = (match.sets_won or 0) + (match.sets_lost or 0)
        for p in Player.query.filter_by(active=True):
            h = history[p.id]
            h["tracked_matches"] += 1
            h["tracked_sets"] += team_sets
    coach = {"subs": 0, "subs_sets": 0, "subs_matches": 0, "timeouts": 0, "timeouts_sets": 0, "timeouts_matches": 0}
    settled = Match.query.filter(Match.status == "settled", Match.id != (exclude_match_id or 0)).all()
    for match in settled:
        sets = (match.sets_won or 0) + (match.sets_lost or 0)
        for key in ("subs", "timeouts"):
            if getattr(match, key) is not None and sets:
                coach[key] += getattr(match, key)
                coach[f"{key}_sets"] += sets
                coach[f"{key}_matches"] += 1
    history["coach"] = coach
    for stat, match in rows:
        h = history[stat.player_id]
        if match.id in tracked:
            h["sets_started"] += stat.sets_started
            h["sets_on_court"] += stat.sets_played
        h["matches"] += 1
        if stat.played:
            h["played"] += 1
            h["sets"] += (match.sets_won or 0) + (match.sets_lost or 0)
            h["attack"] += max(0, stat.points - stat.aces - stat.blocks)
            h["aces"] += stat.aces
            h["blocks"] += stat.blocks
            h["serve_errors"] += stat.serve_errors
    return history


def coach_rates(history):
    """Cambi e timeout medi per set: stima di partenza, poi le partite registrate."""
    c = history.get("coach") or {}
    rates = {"subs": SUBS_PER_SET, "timeouts": TIMEOUTS_PER_SET}
    for key in rates:
        sets, total, matches = c.get(f"{key}_sets", 0), c.get(key, 0), c.get(f"{key}_matches", 0)
        if sets:
            w = matches / (matches + HISTORY_WEIGHT)
            rates[key] = w * total / sets + (1 - w) * rates[key]
    return rates


def simulate(players, history, team_strength, opp_strength, home, rng, n=SIMULATIONS):
    players = [p for p in players if p.role != "A"]  # l'allenatore non segna
    q = set_win_probability(team_strength, opp_strength, home)
    coach = coach_rates(history)
    attack_factor = 1 + (3 - opp_strength) * 0.1
    profiles = {p.id: player_profile(p, history) for p in players}

    per_player = {p.id: {"points": Counter(), "aces": Counter(), "blocks": Counter(),
                         "serve_errors": Counter(), "errors_if_played": Counter(),
                         "played": 0, "card": 0, "top": 0} for p in players}
    results, team_aces, team_blocks = Counter(), Counter(), Counter()
    team_errors, our_points, their_points = Counter(), Counter(), Counter()
    subs_count, timeouts_count = Counter(), Counter()
    first_set, deuce = 0, 0

    for _ in range(n):
        won = lost = 0
        ours = theirs = 0
        had_deuce = False
        subs = timeouts = 0
        while won < 3 and lost < 3:
            we_win = rng.random() < q
            subs += min(MAX_SUBS, _poisson(rng, coach["subs"]))
            # nei set che perdiamo il coach ferma il gioco più spesso
            timeouts += min(MAX_TIMEOUTS, _poisson(rng, coach["timeouts"] * (0.75 if we_win else 1.3)))
            winner, loser = set_points(won + lost + 1, q if we_win else 1 - q, rng)
            had_deuce |= winner > (15 if won + lost + 1 == 5 else 25)
            if we_win:
                won += 1
                ours, theirs = ours + winner, theirs + loser
            else:
                lost += 1
                ours, theirs = ours + loser, theirs + winner
            if won + lost == 1 and we_win:
                first_set += 1
        results[(won, lost)] += 1
        subs_count[subs] += 1
        timeouts_count[timeouts] += 1
        our_points[ours] += 1
        their_points[theirs] += 1
        deuce += had_deuce
        tot_errors = 0
        sets = won + lost
        sim_points, tot_aces, tot_blocks = {}, 0, 0
        for p in players:
            prof, acc = profiles[p.id], per_player[p.id]
            if rng.random() >= prof["play_prob"]:
                for stat in ("points", "aces", "blocks", "serve_errors"):
                    acc[stat][0] += 1
                continue
            acc["played"] += 1
            sets_played = sets * prof["share"]
            r = prof["rates"]
            attack = _poisson(rng, r["attack"] * sets_played * attack_factor)
            aces = _poisson(rng, r["aces"] * sets_played * attack_factor)
            blocks = _poisson(rng, r["blocks"] * sets_played * attack_factor)
            errors = _poisson(rng, r["serve_errors"] * sets_played)
            points = attack + aces + blocks
            acc["points"][points] += 1
            acc["aces"][aces] += 1
            acc["blocks"][blocks] += 1
            acc["serve_errors"][errors] += 1
            acc["errors_if_played"][errors] += 1
            if rng.random() < CARD_PROB:
                acc["card"] += 1
            sim_points[p.id] = points
            tot_aces += aces
            tot_blocks += blocks
            tot_errors += errors
        best = max(sim_points.values(), default=0)
        if best > 0:
            for pid, pts in sim_points.items():
                if pts == best:
                    per_player[pid]["top"] += 1
        team_aces[tot_aces] += 1
        team_blocks[tot_blocks] += 1
        team_errors[tot_errors] += 1

    return {"n": n, "players": per_player, "results": results, "first_set": first_set, "deuce": deuce,
            "starters": {pid: prof["starter"] for pid, prof in profiles.items()},
            "team": {"aces": team_aces, "blocks": team_blocks, "serve_errors": team_errors,
                     "our_points": our_points, "their_points": their_points,
                     "subs": subs_count, "timeouts": timeouts_count}}


def set_points(set_no, winner_q, rng):
    """Punti di un set dato chi lo vince: più il vincitore è favorito, più il distacco è ampio."""
    target = 15 if set_no == 5 else 25
    gap = 2 + _poisson(rng, (2.0 + 8 * max(0.0, winner_q - 0.5)) * target / 25)
    loser = target - gap
    if gap == 2 and rng.random() < 0.45:  # ai vantaggi
        loser = target - 1 + _poisson(rng, 1.2)
        return loser + 2, loser
    return target, max(0, loser)


def _at_least(counter, k, total):
    return sum(c for v, c in counter.items() if v >= k) / total if total else 0.0


def _at_most(counter, k, total):
    return sum(c for v, c in counter.items() if v <= k) / total if total else 0.0


def _label(template, player=None, n=None, starter=True, coach_name=None):
    t = TEMPLATES[template]
    unit = t.get("unit")
    if template == "serve_errors_max" and n == 0:
        return f"{player.name} non sbaglia nessuna battuta"
    if template == "yellow_card" and player.role == "A":
        return f"Il coach {player.name} prende un cartellino giallo"
    if template == "team_serve_errors_max" and n == 0:
        return "Non sbagliamo nessuna battuta in tutta la partita"
    if template == "points_min" and not starter:
        return f"{player.name} entra in campo e fa almeno {n} {unit[0] if n == 1 else unit[1]}"
    return t["label"].format(
        coach=f"Il coach {coach_name}" if coach_name else "L'allenatore",
        p=player.name if player else "",
        n=n,
        unit=(unit[0] if n == 1 else unit[1]) if unit else "",
    )


def calibration(exclude_match_id=None):
    """Quanto si è sbagliato finora, per tipo di scommessa: confronta le probabilità date con quante scommesse
    sono uscite davvero nelle giornate chiuse. Fattore > 1: escono più del previsto (quota da abbassare).
    Con pochi dati il fattore resta vicino a 1."""
    # si confronta con la stima di partenza del calcolo, non con quella già corretta: altrimenti la
    # correzione si annullerebbe da sola a ogni giornata
    rows = (db.session.query(BetOption.template, BetOption.raw_probability, BetOption.outcome)
            .join(Match, BetOption.match_id == Match.id)
            .filter(Match.status == "settled", Match.id != (exclude_match_id or 0),
                    BetOption.raw_probability.isnot(None), BetOption.outcome.in_(("won", "lost"))))
    expected, happened = Counter(), Counter()
    for template, probability, outcome in rows:
        expected[template] += probability
        happened[template] += outcome == "won"
    return {t: min(CALIBRATION_MAX, max(CALIBRATION_MIN,
                                        (happened[t] + CALIBRATION_WEIGHT) / (expected[t] + CALIBRATION_WEIGHT)))
            for t in expected}


def candidates(players, sim, factors=None):
    """Tutte le scommesse sensate (probabilità tra P_MIN e P_MAX), raggruppate per (modello, giocatore).
    factors: correzione per tipo di scommessa imparata dagli esiti (vedi calibration)."""
    n = sim["n"]
    groups = defaultdict(list)
    factors = factors or {}

    def add(template, raw, player=None, threshold=None):
        p = min(0.99, raw * factors.get(template, 1.0))
        if P_MIN <= p <= P_MAX:
            groups[(template, player.id if player else None)].append({
                "template": template,
                "player": player,
                "threshold": threshold,
                "probability": p,
                "raw": raw,
                "label": _label(template, player, threshold, sim["starters"].get(player.id, True) if player else True,
                                coach.name if coach else None),
            })

    coach = next((p for p in players if p.role == "A"), None)
    if coach:
        add("yellow_card", COACH_CARD_PROB, coach)
    for player in players:
        if player.role == "A":
            continue
        acc = sim["players"][player.id]
        for key, t in TEMPLATES.items():
            if t["scope"] != "player" or player.role not in t["roles"]:
                continue
            if key == "plays":
                if not sim["starters"].get(player.id):
                    add(key, acc["played"] / n, player)
            elif key == "yellow_card":
                add(key, acc["card"] / n, player)
            elif key == "top_scorer":
                add(key, acc["top"] / n, player)
            elif t["kind"] == "min":
                counter = acc[t["stat"]]
                for k in range(1, max(counter, default=0) + 1):
                    add(key, _at_least(counter, k, n), player, k)
            elif t["kind"] == "max" and acc["played"]:
                counter = acc["errors_if_played"]
                for k in range(0, max(counter, default=0) + 1):
                    add(key, _at_most(counter, k, acc["played"]), player, k)

    res = sim["results"]
    wins = {k: v / n for k, v in res.items()}
    add("win", sum(v for (w, _), v in wins.items() if w == 3))
    add("win_3_0", wins.get((3, 0), 0))
    add("win_3_1", wins.get((3, 1), 0))
    add("win_3_2", wins.get((3, 2), 0))
    add("tie_break", sum(v for (w, l), v in wins.items() if w + l == 5))
    add("set_min_1", sum(v for (w, _), v in wins.items() if w >= 1))
    add("win_set_1", sim["first_set"] / n)
    add("deuce_set", sim["deuce"] / n)
    for key, stat in (("team_aces_min", "aces"), ("team_blocks_min", "blocks")):
        counter = sim["team"][stat]
        for k in range(1, max(counter, default=0) + 1):
            add(key, _at_least(counter, k, n), None, k)
    for stat in ("subs", "timeouts"):
        counter = sim["team"][stat]
        for k in range(1, max(counter, default=0) + 1):
            add(f"coach_{stat}_min", _at_least(counter, k, n), None, k)
            add(f"coach_{stat}_max", _at_most(counter, k, n), None, k)
    counter = sim["team"]["serve_errors"]
    for k in range(0, max(counter, default=0) + 1):
        add("team_serve_errors_max", _at_most(counter, k, n), None, k)
    # sui punti di squadra solo soglie tonde, a passi di 5
    for key, stat in (("team_points_min", "our_points"), ("opp_points_max", "their_points")):
        counter = sim["team"][stat]
        for k in range(5, max(counter, default=0) + 1, 5):
            p = _at_least(counter, k, n) if key == "team_points_min" else _at_most(counter, k, n)
            add(key, p, None, k)
    return groups


def odds_for(probability):
    return round(min(MAX_ODDS, max(1.05, MARGIN / probability)), 2)


def recent_keys(match):
    recent = (
        Match.query.filter(Match.id != match.id, Match.status.in_(["open", "locked", "settled"]), Match.is_test.is_(False),
                           Match.starts_at < match.starts_at)
        .order_by(Match.starts_at.desc())
        .limit(RECENT_MATCHES)
        .all()
    )
    return {(o.template, o.player_id) for m in recent for o in m.options}


def pick(groups, count, rng, recent=frozenset()):
    """Pesca un mix vario: almeno una scommessa per ogni giocatore (se c'è posto), poi max 2 per giocatore,
    per modello e per famiglia (risultato, battute, ...)."""
    pool = []
    for key, options in groups.items():
        choice = rng.choice(options)  # soglia diversa ogni giornata
        weight = TEMPLATES[choice["template"]]["weight"] * (0.2 if key in recent else 1.0)
        pool.append((weight, choice))

    picked, per_player, per_template, per_family = [], Counter(), Counter(), Counter()
    team_target = max(2, count // 4)
    team_count = 0

    def draw(allowed):
        total = sum(w for w, _ in allowed)
        r = rng.random() * total
        for w, c in allowed:
            r -= w
            if r <= 0:
                break
        return w, c

    def take(item):
        nonlocal team_count
        pool.remove(item)
        c = item[1]
        picked.append(c)
        per_template[c["template"]] += 1
        if c["player"] is not None:
            per_player[c["player"].id] += 1
        else:
            team_count += 1
        family = TEMPLATES[c["template"]].get("family")
        if family:
            per_family[family] += 1

    # 1. una scommessa per giocatore, così ognuno ha la sua (lasciando il posto a quelle di squadra)
    players = list({c["player"].id: c["player"] for _, c in pool if c["player"] is not None}.values())
    rng.shuffle(players)
    for player in players:
        if len(picked) >= count - team_target:
            break
        mine = [(w, c) for w, c in pool if c["player"] is not None and c["player"].id == player.id]
        fresh = [(w, c) for w, c in mine if per_template[c["template"]] < 2
                 and per_family[TEMPLATES[c["template"]].get("family")] < 2]
        take(draw(fresh or mine))

    # 2. il resto, vario
    while pool and len(picked) < count:
        # Le scommesse di squadra hanno un posto garantito, ma non di più.
        need_team = count - len(picked) <= team_target - team_count
        allowed = [
            (w, c) for w, c in pool
            if per_template[c["template"]] < 2
            and (c["player"] is None or per_player[c["player"].id] < 2)
            and per_family[TEMPLATES[c["template"]].get("family")] < 2
            and not (c["player"] is None and team_count >= team_target)
            and not (need_team and c["player"] is not None)
        ]
        if not allowed:
            allowed = [(w, c) for w, c in pool if per_template[c["template"]] < 3]
            if not allowed:
                break
        take(draw(allowed))
    return picked


DEFAULT_COUNT = 30  # scommesse generate per partita, se non si chiede un numero diverso


def generate_options(match, count=DEFAULT_COUNT, team_strength=3, seed=None):
    """Sostituisce le scommesse generate della partita con un nuovo set. Quelle proposte dagli utenti restano."""
    rng = random.Random(seed)
    players = Player.query.filter_by(active=True, absent=False).all()  # gli assenti non giocano: niente scommesse
    history = load_history(exclude_match_id=match.id)
    sim = simulate(players, history, team_strength, match.opponent.strength, match.home, rng)
    picked = pick(candidates(players, sim, calibration(match.id)), count, rng, recent_keys(match))

    kept = [o for o in match.options if o.proposed_by_id]
    for option in match.options:
        if not option.proposed_by_id:
            db.session.delete(option)
    match.options = kept
    for c in picked:
        match.options.append(BetOption(
            template=c["template"],
            player_id=c["player"].id if c["player"] else None,
            threshold=c["threshold"],
            label=c["label"],
            probability=round(c["probability"], 4),
            raw_probability=round(c["raw"], 4),
            odds=odds_for(c["probability"]),
        ))
    return match.options
