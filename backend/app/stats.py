"""Numeri di contorno al gioco: andamento della classifica, riepilogo di una giornata, badge e record,
classifiche interne della squadra. Tutto calcolato al volo da giocate e movimenti, niente da salvare."""
import math
from collections import Counter, defaultdict

from flask import current_app

from .models import Bet, BetOption, Match, Multiple, MultipleLeg, Player, PlayerStat, Prediction, Transaction, User, db, iso

LUCKY_ODDS = 8.0  # "colpo grosso": vincere a questa quota o più
MIRACLE_ODDS = 20.0  # "miracolo" (leggendario): la quota massima di una singola, o una multipla
KAMIKAZE_STAKE = 500  # "kamikaze": una puntata singola da almeno tanto


def _settled_matches():
    return Match.query.filter(Match.status == "settled").order_by(Match.settled_at).all()


def history():
    """Totale di ognuno (saldo + punti in gioco) dopo ogni giornata chiusa."""
    matches = _settled_matches()
    users = User.query.order_by(User.name).all()
    txs = Transaction.query.order_by(Transaction.created_at).all()
    settled_at = {m.id: m.settled_at for m in Match.query.filter(Match.settled_at.isnot(None))}
    bets = Bet.query.all()
    option_match = dict(db.session.query(BetOption.id, BetOption.match_id).all())
    multiples = Multiple.query.all()

    def closed_at_bet(b):
        return settled_at.get(option_match.get(b.option_id))

    def closed_at_multiple(m):
        times = [settled_at.get(option_match.get(leg.option_id)) for leg in m.legs]
        return max(times) if m.status != "pending" and all(times) else None

    points = []
    for m in matches:
        t = m.settled_at
        balance = Counter()
        for tx in txs:
            if tx.created_at <= t:
                balance[tx.user_id] += tx.amount
        in_play = Counter()
        for b in bets:
            closed = closed_at_bet(b)
            if b.created_at <= t and (b.status == "pending" or (closed and closed > t)):
                in_play[b.user_id] += b.stake
        for mu in multiples:
            closed = closed_at_multiple(mu)
            if mu.created_at <= t and (mu.status == "pending" or (closed and closed > t)):
                in_play[mu.user_id] += mu.stake
        joined = {u.id for u in users if u.created_at <= t}
        points.append({u.id: balance[u.id] + in_play[u.id] for u in users if u.id in joined})
    return {
        "matchdays": [{"match_id": m.id, "label": m.opponent.name, "date": iso(m.starts_at)} for m in matches],
        "users": [{"id": u.id, "name": u.name, "totals": [p.get(u.id) for p in points]} for u in users],
    }


def _ranks(totals):
    """Posizione in classifica (con pari merito) da {utente: totale}."""
    ordered = sorted(totals.values(), reverse=True)
    return {uid: ordered.index(v) + 1 for uid, v in totals.items()}


def _day_nets(match):
    """Guadagno netto di ogni utente in una giornata: vincite - puntate sulle sue scommesse,
    più il premio del pronostico (il bonus uguale per tutti non conta)."""
    net = Counter()
    for o in match.options:
        for b in o.bets:
            net[b.user_id] += (b.payout or 0) - b.stake
    prize = current_app.config["PREDICTION_PRIZE"]
    for p in Prediction.query.filter_by(match_id=match.id, correct=True):
        net[p.user_id] += prize
    return net


def recap(match, user):
    """Com'è andata la giornata: per l'utente e per tutti."""
    hist = history()
    ids = [d["match_id"] for d in hist["matchdays"]]
    k = ids.index(match.id)
    after = {u["id"]: u["totals"][k] for u in hist["users"] if u["totals"][k] is not None}
    before = {u["id"]: u["totals"][k - 1] for u in hist["users"] if k and u["totals"][k - 1] is not None}
    r_after, r_before = _ranks(after), _ranks(before) if before else {}

    my_bets = [b for o in match.options for b in o.bets if b.user_id == user.id]
    nets = _day_nets(match)
    names = {u.id: u.name for u in User.query}
    best_uid = max(nets, key=nets.get) if nets else None
    wins = [b for o in match.options if o.outcome == "won" for b in o.bets]
    lucky = max(wins, key=lambda b: b.odds, default=None)
    pred = Prediction.query.filter_by(match_id=match.id, user_id=user.id).first()
    top = max((s for s in match.stats if s.played), key=lambda s: s.points, default=None)
    return {
        "me": {
            "won": sum(1 for b in my_bets if b.status == "won"), "lost": sum(1 for b in my_bets if b.status == "lost"),
            "net": nets.get(user.id, 0), "played": bool(my_bets),
            "rank_after": r_after.get(user.id), "rank_before": r_before.get(user.id),
            "prediction": f"{pred.sets_won}-{pred.sets_lost}" if pred else None,
            "prediction_correct": pred.correct if pred else None,
        },
        "players": len(after),
        "best": {"name": names[best_uid], "net": nets[best_uid]} if best_uid is not None and nets[best_uid] > 0 else None,
        "lucky": {"name": lucky.user.name, "label": lucky.option.label, "odds": lucky.odds} if lucky else None,
        "top_scorer": {"name": top.player.name, "points": top.points} if top and top.points else None,
        "exact": [names[p.user_id] for p in Prediction.query.filter_by(match_id=match.id, correct=True)],
    }


# Obiettivi da sbloccare: (chiave, icona, nome, descrizione, chiave del contatore, traguardo)
ACHIEVEMENTS = [
    ("first_bet", "🐣", "Primo passo", "Fai la tua prima giocata", "bets", 1),
    ("bets_25", "🎟️", "Scommettitore", "Fai 25 giocate", "bets", 25),
    ("bets_100", "🏛️", "Veterano", "Fai 100 giocate", "bets", 100),
    ("first_win", "✅", "Prima vittoria", "Vinci una giocata", "wins", 1),
    ("streak_5", "🎯", "Cecchino", "Vinci 5 giocate di fila", "streak", 5),
    ("streak_10", "🔥", "Infallibile", "Vinci 10 giocate di fila", "streak", 10),
    ("lucky_8", "🍀", "Colpo grosso", "Vinci una giocata a quota 8 o più", "lucky_8", 1),
    ("lucky_20", "🦄", "Miracolo", "Vinci una giocata a quota 20 o più", "lucky_20", 1),
    ("kamikaze", "💣", "Kamikaze", "Punta almeno 500 su una sola giocata", "kamikaze", 1),
    ("rich", "💰", "Paperone", "Arriva a 3.000 punti in classifica", "best_total", 3000),
    ("golden_day", "📈", "Giornata d'oro", "Guadagna almeno 1.000 punti in una giornata", "best_day", 1000),
    ("combo", "🧩", "Combinatore", "Vinci una multipla", "multi_wins", 1),
    ("combo_4", "🧠", "Stratega", "Vinci una multipla da 4 scommesse", "multi_4", 1),
    ("exact_1", "🔮", "Indovino", "Indovina un risultato esatto", "exact", 1),
    ("exact_3", "🧙", "Mago", "Indovina 3 risultati esatti", "exact", 3),
    ("present_5", "📅", "Sempre presente", "Gioca 5 giornate di fila", "presence", 5),
    ("king", "👑", "Re della giornata", "Fai la giornata migliore di tutti", "kings", 1),
    ("king_3", "🏆", "Dinastia", "Sii il re della giornata 3 volte", "kings", 3),
    ("top", "🥇", "In vetta", "Sii primo in classifica dopo una giornata", "top", 1),
    ("comeback", "🔄", "Rimonta", "Sali di almeno 3 posizioni in una giornata", "climb", 3),
    # figurine
    ("stk_first", "🃏", "Collezionista", "Apri la tua prima bustina di figurine", "packs_opened", 1),
    ("stk_10", "📒", "Album avviato", "Trova 10 figurine diverse", "stk_distinct", 10),
    ("stk_epic", "🥇", "Occhio fino", "Trova 3 figurine d'oro o di platino", "stk_epic", 3),
    ("stk_commons", "👥", "Tutta la squadra", "Trova la figurina di bronzo di ogni giocatore", "stk_commons_pct", 100),
    ("stk_player", "🧩", "Poker", "Trova tutte e 4 le rarità di un giocatore", "stk_player4", 1),
    ("stk_half", "📚", "Mezzo album", "Completa metà della collezione", "stk_pct", 50),
    ("stk_legend", "💠", "Platino", "Trova una figurina di platino", "stk_legend", 1),
    ("stk_all", "🏅", "Album completo", "Completa tutta la collezione", "stk_pct", 100),
    ("stk_swap", "🔁", "Scambista", "Scambia 10 doppioni con una figurina nuova", "stk_swaps", 1),
    ("stk_diamond", "💎", "Diamante", "Trova una maglia diamante in una bustina", "stk_jersey", 1),
    # segreti nascosti nell'app: gli indizi sono vaghi apposta
    ("egg_1", "🥚", "Curioso", "Trova un segreto nascosto nell'app", "eggs", 1),
    ("egg_all", "🐉", "Detective", "Trova tutti e 3 i segreti: lo stemma ha pazienza, il pallone conta fino a sette, "
     "la notte porta consiglio", "eggs", 3),
]


# rarità, per colori e popup: bronzo facile, argento, oro, leggendario quasi impossibile
TIERS = {
    "bronze": {"first_bet", "first_win", "kamikaze", "bets_25", "stk_first", "stk_10", "stk_swap"},
    "silver": {"lucky_8", "combo", "exact_1", "golden_day", "king", "present_5", "streak_5", "stk_epic", "stk_commons"},
    "gold": {"bets_100", "rich", "top", "comeback", "exact_3", "combo_4", "stk_player", "stk_half", "stk_legend",
             "egg_1"},
    "legendary": {"streak_10", "lucky_20", "king_3", "stk_all", "stk_diamond", "egg_all"},
}
TIER_OF = {key: tier for tier, keys in TIERS.items() for key in keys}


def _counters():
    """Tutti i contatori degli obiettivi, per ogni utente, in un passaggio solo."""
    c = defaultdict(Counter)
    for b in Bet.query.all():
        c[b.user_id]["bets"] += 1
        if b.stake >= KAMIKAZE_STAKE:
            c[b.user_id]["kamikaze"] = 1
    for m in Multiple.query.all():
        c[m.user_id]["bets"] += 1
        if m.status == "won":
            c[m.user_id]["multi_wins"] += 1
            if len(m.legs) >= 4:
                c[m.user_id]["multi_4"] = 1

    # giocate chiuse in ordine di chiusura della giornata: vittorie, serie, quote
    settled = (db.session.query(Bet).join(BetOption, Bet.option_id == BetOption.id)
               .join(Match, BetOption.match_id == Match.id).filter(Match.status == "settled")
               .order_by(Match.settled_at, Bet.id).all())
    run = Counter()
    for b in settled:
        u = c[b.user_id]
        if b.status == "won":
            u["wins"] += 1
            run[b.user_id] += 1
            u["streak"] = max(u["streak"], run[b.user_id])
            if b.odds >= LUCKY_ODDS:
                u["lucky_8"] = 1
            if b.odds >= MIRACLE_ODDS:
                u["lucky_20"] = 1
        elif b.status == "lost":
            run[b.user_id] = 0
    for m in Multiple.query.filter_by(status="won"):
        c[m.user_id]["wins"] += 1
        if m.odds >= LUCKY_ODDS:
            c[m.user_id]["lucky_8"] = 1
        if m.odds >= MIRACLE_ODDS:
            c[m.user_id]["lucky_20"] = 1
    for p in Prediction.query.filter_by(correct=True):
        c[p.user_id]["exact"] += 1

    # giornate: re, giornata migliore, presenza consecutiva
    matches = _settled_matches()
    present = Counter()
    for m in matches:
        nets = _day_nets(m)
        played = {b.user_id for o in m.options for b in o.bets}
        for uid in list(c) + list(nets):
            present[uid] = present[uid] + 1 if uid in played else 0
            c[uid]["presence"] = max(c[uid]["presence"], present[uid])
        for uid, net in nets.items():
            c[uid]["best_day"] = max(c[uid]["best_day"], net)
        if nets:
            king = max(nets, key=nets.get)
            if nets[king] > 0:
                c[king]["kings"] += 1

    # classifica giornata per giornata: vetta, rimonte, punteggio massimo
    hist = history()
    for k in range(len(hist["matchdays"])):
        totals = {u["id"]: u["totals"][k] for u in hist["users"] if u["totals"][k] is not None}
        ranks = _ranks(totals)
        before = _ranks({u["id"]: u["totals"][k - 1] for u in hist["users"]
                         if k and u["totals"][k - 1] is not None}) if k else {}
        for uid, total in totals.items():
            c[uid]["best_total"] = max(c[uid]["best_total"], total)
            if ranks[uid] == 1 and len(totals) > 1:
                c[uid]["top"] = 1
            if uid in before:
                c[uid]["climb"] = max(c[uid]["climb"], before[uid] - ranks[uid])
    return c


def achievements():
    """Per ogni utente gli obiettivi con il progresso. Restituisce {utente: [obiettivi]}."""
    counters = _counters()
    from . import eggs, stickers
    for source in (stickers.counters(), eggs.counters()):
        for uid, extra in source.items():
            counters.setdefault(uid, Counter()).update(extra)
    out = {}
    for uid in [u.id for u in User.query]:
        cnt = counters.get(uid, Counter())
        out[uid] = [{"key": key, "icon": icon, "name": name, "desc": desc, "target": target, "tier": TIER_OF[key],
                     "progress": min(cnt[stat], target), "unlocked": cnt[stat] >= target}
                    for key, icon, name, desc, stat, target in ACHIEVEMENTS]
    return out


def records():
    """Record della lega."""
    users = {u.id: u.name for u in User.query}
    bets = (db.session.query(Bet).join(BetOption, Bet.option_id == BetOption.id)
            .join(Match, BetOption.match_id == Match.id).filter(Match.status == "settled", Bet.status == "won").all())
    out = []
    top_odds = max(bets, key=lambda b: b.odds, default=None)
    if top_odds:
        out.append({"title": "Quota più alta vinta", "value": f"{top_odds.odds:.2f}".replace(".", ","),
                    "who": users[top_odds.user_id], "detail": top_odds.option.label})
    top_pay = max(bets, key=lambda b: b.payout, default=None)
    if top_pay:
        out.append({"title": "Vincita più grossa", "value": f"{top_pay.payout} pt", "who": users[top_pay.user_id],
                    "detail": top_pay.option.label})
    best = None
    for m in _settled_matches():
        nets = _day_nets(m)
        if nets:
            uid = max(nets, key=nets.get)
            if nets[uid] > 0 and (not best or nets[uid] > best["net"]):
                best = {"who": users[uid], "net": nets[uid], "match": m.opponent.name}
    if best:
        out.append({"title": "Giornata migliore", "value": f"+{best['net']} pt", "who": best["who"],
                    "detail": f"vs {best['match']}"})
    exact = Counter(p.user_id for p in Prediction.query.filter_by(correct=True))
    if exact:
        uid, n = exact.most_common(1)[0]
        out.append({"title": "Più risultati esatti", "value": str(n), "who": users[uid], "detail": ""})
    return out


# classifiche della squadra: chiave, titolo, unità, True se vince chi ne ha di più (False: chi ne ha di meno)
RANKED = [
    ("points", "Punti", "pt", True),
    ("attack", "Attacchi punto", "pt", True),
    ("aces", "Ace", "ace", True),
    ("blocks", "Muri punto", "muri", True),
    ("attacks_in_play", "Attacchi in campo", "", True),
    ("serves_in_play", "Battute in campo", "", True),
    ("attack_errors", "Errori in attacco", "err.", False),
    ("blocked", "Murate prese", "", False),
    ("serve_errors", "Errori in battuta", "err.", False),
    ("other_errors", "Altri errori", "err.", False),
    ("errors", "Errori in tutto", "err.", False),
]
MIN_ATTACKS = 20  # per le percentuali d'attacco servono abbastanza attacchi


def team_rankings(min_sets=3, top=5):
    """Classifiche interne della squadra sulla stagione (partite iniziate in cui il giocatore è entrato).
    Per ogni statistica il totale e la media a set (chi ha giocato almeno min_sets set); più % punto ed
    efficienza in attacco per chi ha almeno MIN_ATTACKS attacchi."""
    from .report import efficiency
    rows = (db.session.query(PlayerStat, Match).join(Match, PlayerStat.match_id == Match.id)
            .join(Player, PlayerStat.player_id == Player.id)
            .filter(PlayerStat.played.is_(True), Player.role != "A", Match.status.in_(("locked", "settled")),
                    Match.is_test.is_(False)))
    tot = defaultdict(Counter)
    names = {}
    for s, m in rows:
        names[s.player_id] = s.player.name
        t = tot[s.player_id]
        attack = max(0, s.points - s.aces - s.blocks)
        values = {"points": s.points, "attack": attack, "aces": s.aces, "blocks": s.blocks,
                  "attacks_in_play": s.attacks_in_play or 0, "serves_in_play": s.serves_in_play or 0,
                  "attack_errors": s.attack_errors or 0, "blocked": s.blocked or 0,
                  "serve_errors": s.serve_errors or 0, "other_errors": s.other_errors or 0}
        values["errors"] = values["attack_errors"] + values["blocked"] + values["serve_errors"] + values["other_errors"]
        t.update(values)
        # set giocati: dallo scout o dal referto; se mancano, tutti i set della partita
        t["sets"] += s.sets_played or ((m.sets_won or 0) + (m.sets_lost or 0))
        t["matches"] += 1

    def ordered(items, more_is_better):
        items.sort(key=lambda x: (-x["value"] if more_is_better else x["value"], x["name"]))
        return items[:top]

    out = []
    for key, title, unit, more in RANKED:
        totals = [{"player_id": pid, "name": names[pid], "value": t[key]} for pid, t in tot.items()]
        per_set = [{"player_id": pid, "name": names[pid], "value": round(t[key] / t["sets"], 2)}
                   for pid, t in tot.items() if t["sets"] >= min_sets]
        if not any(x["value"] for x in totals) and more:
            continue  # nessuno l'ha mai fatto (per esempio niente scout): classifica inutile
        out.append({"key": key, "title": title, "unit": unit, "more_is_better": more,
                    "total": ordered(totals, more), "per_set": ordered(per_set, more)})
    pct = {"kill_pct": ("% punto in attacco", []), "attack_eff": ("Efficienza in attacco", [])}
    for pid, t in tot.items():
        e = efficiency(t["attack"], t["attack_errors"], t["blocked"], t["attacks_in_play"], t["aces"],
                       t["serve_errors"], t["serves_in_play"])
        if e["attacks"] >= MIN_ATTACKS:
            for k in pct:
                pct[k][1].append({"player_id": pid, "name": names[pid], "value": e[k]})
    for k, (title, items) in pct.items():
        if items:
            best = ordered(items, True)
            out.append({"key": k, "title": title, "unit": "%", "more_is_better": True, "percent": True,
                        "total": best, "per_set": best})
    return out


def prize_eligibility():
    """Chi può vincere il primo premio: almeno PRIZE_MIN_BETS giocate (singole o multiple) e almeno una giocata
    in metà delle giornate chiuse. Il pronostico gratuito non basta: bisogna aver rischiato dei punti.
    Restituisce {user_id: {"bets", "matches", "eligible"}} più quante giornate servono e quante sono chiuse."""
    cfg = current_app.config
    settled = {m.id for m in _settled_matches()}
    need_matches = math.ceil(len(settled) * cfg["PRIZE_MIN_MATCH_SHARE"])
    bets = Counter()
    played = defaultdict(set)
    for user_id, match_id in db.session.query(Bet.user_id, BetOption.match_id).join(BetOption, Bet.option_id == BetOption.id):
        bets[user_id] += 1
        if match_id in settled:
            played[user_id].add(match_id)
    for m in Multiple.query.all():
        bets[m.user_id] += 1
    legs = (db.session.query(Multiple.user_id, BetOption.match_id)
            .join(MultipleLeg, MultipleLeg.multiple_id == Multiple.id)
            .join(BetOption, MultipleLeg.option_id == BetOption.id))
    for user_id, match_id in legs:
        if match_id in settled:
            played[user_id].add(match_id)
    users = {}
    for (uid,) in db.session.query(User.id):
        n_bets, n_matches = bets[uid], len(played[uid])
        users[uid] = {"bets": n_bets, "matches": n_matches,
                      "eligible": n_bets >= cfg["PRIZE_MIN_BETS"] and n_matches >= need_matches}
    return {"users": users, "min_bets": cfg["PRIZE_MIN_BETS"], "min_matches": need_matches,
            "settled_matches": len(settled)}
