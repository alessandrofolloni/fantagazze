"""Scout live: regole del set e ricostruzione di punteggio, formazioni e statistiche dagli eventi.

Gli eventi (ScoutEvent) sono l'unica fonte: annullare vuol dire cancellare l'ultimo evento e
ricalcolare. Così punteggio, set e tabellino restano sempre coerenti tra loro.
"""
import json
from collections import Counter

from .models import FIELD_ROLES, Player, PlayerStat, ScoutEvent, db

POINT_US = {"attack", "ace", "block", "opp_error", "unknown"}  # come abbiamo fatto punto
# come l'hanno fatto loro; "blocked" = murata presa: il nostro attacco fermato dal loro muro;
# "rec_error" = ace loro (errore in ricezione di un nostro); "def_error" = loro attacco non difeso da un nostro
POINT_THEM = {"serve_error", "attack_error", "blocked", "other_error", "opp_point", "rec_error", "def_error", "unknown"}
PLAYER_NEEDED = {"attack", "ace", "block", "serve_error", "blocked", "rec_error", "def_error"}
# qualità: ++ ottima, + buona, - scarsa; per l'attacco in campo anche "cov" (murato ma coperto, torna indietro)
QUALITY = {"++", "+", "-"}
RALLY_QUALITY = {"attack": {"+", "-", "cov"}, "serve": {"++", "+", "-"}}
Q_KEY = {"++": "pp", "+": "p", "-": "m", "cov": "cov"}
# azioni senza punto, per contare i tentativi (efficienza): attacco o battuta rimasti in gioco
RALLY = {"attack": "attacks_in_play", "serve": "serves_in_play"}  # qui il giocatore è obbligatorio
STAT_OF = {"attack": None, "ace": "aces", "block": "blocks"}
MAX_SUBS, MAX_TIMEOUTS = 6, 2  # per set, regolamento FIPAV
# Cartellini: giallo = avvertimento; rosso = penalità (punto agli avversari);
# espulsione = giallo e rosso insieme; squalifica = giallo e rosso separati.
CARDS = {"yellow": "giallo", "red": "rosso", "expulsion": "espulsione", "disqualification": "squalifica"}
TIMEOUT_CALLERS = {"coach": "allenatore", "player": "capitano", "them": "avversari"}
ZONES = range(1, 7)  # zone del campo, ognuna dal punto di vista di chi ci gioca: 4 3 2 a rete, 5 6 1 dietro
# azioni d'attacco su cui si può segnare la freccia (campetto): nostre e loro
OUR_ATTACKS = {("point_us", "attack"), ("point_them", "attack_error"), ("point_them", "blocked"), ("rally", "attack")}
OUR_SERVES = {("point_us", "ace"), ("point_them", "serve_error"), ("rally", "serve")}
THEIR_ATTACK = ("point_them", "opp_point")
ARROW_RANGE = (-0.2, 1.2)  # un po' fuori dalle linee: battute da dietro il fondo, palloni fuori


def zone_of(x, y):
    """Zona (1-6) di un punto del campetto: sotto chi attacca, sopra chi riceve, ognuno dal suo punto di vista."""
    col = min(2, max(0, int(min(max(x, 0), 0.999) * 3)))
    y = min(max(y, 0), 1)
    if y >= 0.5:  # metà di chi attacca, vista da sotto: 4 3 2 a rete, 5 6 1 dietro
        front = y < 0.5 + 1 / 6
        return (4, 3, 2)[col] if front else (5, 6, 1)[col]
    front = y > 0.5 - 1 / 6  # metà avversaria, vista da sopra: 2 3 4 a rete, 1 6 5 dietro
    return (2, 3, 4)[col] if front else (1, 6, 5)[col]


def rotate(court):
    """Cambio palla: chi era in P2 va in P1 a battere, tutti girano di un posto."""
    return court[1:] + court[:1]


def set_target(set_no):
    return 15 if set_no == 5 else 25


def set_over(set_no, us, them):
    target = set_target(set_no)
    return max(us, them) >= target and abs(us - them) >= 2


def validate_set_scores(scores):
    """Controlla una lista di set [[noi, loro], ...] tutti conclusi; restituisce (vinti, persi)."""
    won = lost = 0
    for i, pair in enumerate(scores, 1):
        try:
            us, them = (int(x) for x in pair)
        except (TypeError, ValueError):
            raise ValueError(f"Set {i}: punteggio non valido")
        if us < 0 or them < 0 or not set_over(i, us, them):
            raise ValueError(f"Set {i}: {us}-{them} non è un set concluso")
        if max(us, them) > set_target(i) and abs(us - them) != 2:
            raise ValueError(f"Set {i}: ai vantaggi si vince di 2 punti esatti")
        if won == 3 or lost == 3:
            raise ValueError("Ci sono set dopo la fine della partita")
        if us > them:
            won += 1
        else:
            lost += 1
    return won, lost


def replay(events):
    """Ripercorre gli eventi in ordine. Restituisce lo stato della partita (senza toccare il database)."""
    sets = [[0, 0]]
    lineups = {}  # set -> {"court": [...], "libero": [...]}
    court, libero = [], []
    # posizioni: se lo scout le ha segnate, court è in ordine P1..P6 e l'app segue rotazioni e battuta
    positions, serving = False, None  # serving: "us" | "them"
    rallies = []  # ogni punto: set, formazione in campo (se con posizioni), chi ha fatto punto, chi batteva
    opp_court = []  # numeri degli avversari in campo (facoltativi); con le posizioni, in ordine P1..P6
    opp_positions = False
    serve_marked = False  # in questo scambio la battuta è già stata segnata a mano
    auto_serves = 0  # battute in campo contate da sole (chi era in P1 quando battevamo noi)
    stats = {}
    finished = False
    subs, timeouts, opp_timeouts = Counter(), Counter(), Counter()  # per set
    coach_timeouts = 0

    def st(pid):
        return stats.setdefault(pid, {"points": 0, "aces": 0, "blocks": 0, "serve_errors": 0, "attack_errors": 0,
                                      "other_errors": 0, "blocked": 0, "attacks_in_play": 0,
                                      "serves_in_play": 0, "yellow_card": False, "red_card": False, "extra": Counter(),
                                      "sets": set(), "started": set()})

    # come sono arrivati i punti, per squadra e per set: noi (attacco, ace, muro, errori loro…) e loro
    breakdown = [{"us": Counter(), "them": Counter()}]

    def score(side):
        """Un punto (side 0 = noi, 1 = loro); chiude il set e la partita quando serve."""
        nonlocal court, libero, finished, serving, positions, serve_marked, opp_court, opp_positions
        serve_marked = False
        set_no = len(sets)
        rallies.append({"set": set_no, "court": tuple(court) if positions else None,
                        "won": side == 0, "serving": serving})
        if positions and serving:
            if side == 0 and serving == "them":
                court = rotate(court)
            if side == 1 and serving == "us" and opp_positions and len(opp_court) == 6:
                opp_court = rotate(opp_court)  # cambio palla loro: ruotano anche gli avversari
            serving = "us" if side == 0 else "them"
        sets[-1][side] += 1
        us, them = sets[-1]
        if set_over(set_no, us, them):
            won = sum(1 for a, b in sets if a > b)
            if won == 3 or len(sets) - won == 3:
                finished = True
            else:
                sets.append([0, 0])
                breakdown.append({"us": Counter(), "them": Counter()})
                court, libero = [], []  # nuovo set: serve la formazione
                positions, serving = False, None
                if opp_positions:
                    opp_positions = False  # anche gli avversari ripartono da una formazione nuova

    for e in events:
        set_no = len(sets)
        if e.kind == "lineup":
            lineup = e.players
            court, libero = list(lineup.get("court", [])), list(lineup.get("libero", []))
            positions = bool(lineup.get("positions"))
            serving = lineup.get("serve") if positions else None
            lineups[set_no] = {"court": court[:], "libero": libero[:], "positions": positions,
                               "serve": serving}
            for pid in court:
                st(pid)["started"].add(set_no)
            for pid in court + libero:
                st(pid)["sets"].add(set_no)
        elif e.kind == "sub":
            court = [e.player_id if pid == e.player_out_id else pid for pid in court]
            st(e.player_id)["sets"].add(set_no)
            subs[set_no] += 1
        elif e.kind == "opp_lineup":
            opp_court = list(e.players.get("numbers", []))
            opp_positions = bool(e.players.get("positions"))
        elif e.kind in ("reception", "defense"):
            s = st(e.player_id)
            s["sets"].add(set_no)
            s["extra"][f"{'rec' if e.kind == 'reception' else 'def'}_{Q_KEY[e.quality]}"] += 1
        elif e.kind == "timeout":
            if e.detail == "them":
                opp_timeouts[set_no] += 1
            else:
                timeouts[set_no] += 1
                coach_timeouts += (e.detail or "coach") == "coach"
        elif e.kind == "card":
            card = e.detail or "yellow"
            s = st(e.player_id)
            s["sets"].add(set_no)
            if card != "red":
                s["yellow_card"] = True
            if card != "yellow":
                s["red_card"] = True
            if card == "red":
                breakdown[-1]["them"]["penalty"] += 1
                score(1)  # penalità: punto agli avversari
        elif e.kind == "rally":
            s = st(e.player_id)
            s["sets"].add(set_no)
            s[RALLY[e.detail]] += 1
            if e.quality:
                s["extra"][f"{'att' if e.detail == 'attack' else 'srv'}_{Q_KEY[e.quality]}"] += 1
            if e.detail == "serve":
                serve_marked = True
        elif e.kind in ("point_us", "point_them"):
            # battevamo noi e lo scambio non è finito né con un ace né con una battuta sbagliata: la battuta di
            # chi era in P1 è sicuramente andata in campo, la si conta da sola (se non l'ha già segnata lo scout)
            if positions and serving == "us" and court and not serve_marked and e.detail not in ("ace", "serve_error"):
                st(court[0])["serves_in_play"] += 1
                auto_serves += 1
            if e.player_id:
                s = st(e.player_id)
                s["sets"].add(set_no)
                if e.kind == "point_us" and e.detail in STAT_OF:
                    s["points"] += 1
                    if STAT_OF[e.detail]:
                        s[STAT_OF[e.detail]] += 1
                elif e.detail == "serve_error":
                    s["serve_errors"] += 1
                elif e.detail == "attack_error":
                    s["attack_errors"] += 1
                elif e.detail == "other_error":
                    s["other_errors"] += 1
                elif e.detail == "blocked":
                    s["blocked"] += 1
                elif e.detail == "rec_error":
                    s["extra"]["rec_err"] += 1
                elif e.detail == "def_error":
                    s["extra"]["def_err"] += 1
            breakdown[-1]["us" if e.kind == "point_us" else "them"][e.detail or "unknown"] += 1
            score(0 if e.kind == "point_us" else 1)

    current = len(sets)
    done_sets = sets if finished else sets[:-1]
    return {
        "sets": sets,
        "completed": done_sets,
        "current_set": current,
        "sets_won": sum(1 for a, b in done_sets if a > b),
        "sets_lost": sum(1 for a, b in done_sets if a < b),
        "finished": finished,
        "court": court,
        "libero": libero,
        "has_lineup": current in lineups,
        "positions": positions,
        "serving": serving,
        # chi batte adesso per noi (P1), se si seguono le posizioni
        "server": court[0] if positions and serving == "us" and court else None,
        "rallies": rallies,
        "auto_serves": auto_serves,
        "serve_marked": serve_marked,
        "opp_court": opp_court,
        "opp_positions": opp_positions,
        # chi batte per loro (P1), se si seguono le loro posizioni
        "opp_server": opp_court[0] if opp_positions and serving == "them" and len(opp_court) == 6 else None,
        "lineups": lineups,
        "stats": stats,
        "subs": sum(subs.values()),
        "timeouts": coach_timeouts,  # quelli chiamati dal nostro allenatore (per le scommesse)
        "set_subs": subs[current],
        "set_timeouts": timeouts[current],
        "set_opp_timeouts": opp_timeouts[current],
        "breakdown": breakdown,
        "opp_timeouts": sum(opp_timeouts.values()),
        "team_timeouts": sum(timeouts.values()),
    }


def events_of(match):
    return ScoutEvent.query.filter_by(match_id=match.id).order_by(ScoutEvent.id).all()


def rebuild(match, events=None):
    """Riporta su partita e tabellino quello che dicono gli eventi."""
    events = events_of(match) if events is None else events
    state = replay(events)
    if events:
        match.set_scores = state["sets"] if state["sets"] != [[0, 0]] else []
        match.sets_won, match.sets_lost = state["sets_won"], state["sets_lost"]
        match.subs, match.timeouts = state["subs"], state["timeouts"]
    else:  # annullato anche l'ultimo evento: si torna a zero
        match.set_scores, match.sets_won, match.sets_lost = [], None, None
        match.subs = match.timeouts = None

    existing = {s.player_id: s for s in match.stats}
    for pid, s in state["stats"].items():
        stat = existing.get(pid)
        if not stat:
            stat = PlayerStat(match_id=match.id, player_id=pid)
            db.session.add(stat)
            existing[pid] = stat
        stat.played = True
        stat.points, stat.aces, stat.blocks = s["points"], s["aces"], s["blocks"]
        stat.serve_errors, stat.yellow_card, stat.red_card = s["serve_errors"], s["yellow_card"], s["red_card"]
        stat.attack_errors, stat.other_errors = s["attack_errors"], s["other_errors"]
        stat.blocked, stat.attacks_in_play, stat.serves_in_play = s["blocked"], s["attacks_in_play"], s["serves_in_play"]
        stat.extra_json = json.dumps(dict(s["extra"])) if s["extra"] else None
        stat.sets_played, stat.sets_started = len(s["sets"]), len(s["started"])
    for pid, stat in existing.items():
        if pid not in state["stats"]:  # c'era solo per un evento poi annullato
            stat.played, stat.yellow_card, stat.red_card = False, False, False
            stat.points = stat.aces = stat.blocks = stat.serve_errors = 0
            stat.attack_errors = stat.other_errors = 0
            stat.blocked = stat.attacks_in_play = stat.serves_in_play = 0
            stat.extra_json = None
            stat.sets_played = stat.sets_started = 0
    return state


def add_event(match, user, data):
    """Valida e registra un evento. Restituisce lo stato ricostruito."""
    state = replay(events_of(match))
    if state["finished"]:
        raise ValueError("La partita è finita: per correggere usa Annulla")
    kind = data.get("kind")
    event = ScoutEvent(match_id=match.id, set_no=state["current_set"], kind=kind, user_id=user.id,
                       client_id=(str(data.get("client_id") or "")[:40] or None))

    def player(key="player_id", required=True):
        pid = data.get(key)
        if pid in (None, ""):
            if required:
                raise ValueError("Scegli il giocatore")
            return None
        p = db.session.get(Player, int(pid))
        if not p:
            raise ValueError("Giocatore inesistente")
        return p.id

    if kind == "lineup":
        if state["has_lineup"] and sum(state["sets"][-1]) > 0:
            raise ValueError("Set già iniziato: per cambiare qualcuno usa Cambio")
        court = [int(x) for x in (data.get("court") or [])]
        libero = [int(x) for x in (data.get("libero") or [])]
        if not 1 <= len(court) <= 6 or len(set(court)) != len(court):
            raise ValueError("Scegli fino a 6 giocatori in campo")
        if len(libero) > 2 or set(libero) & set(court):
            raise ValueError("Libero non valido")
        found = {p.id: p.role for p in Player.query.filter(Player.id.in_(court + libero))}
        if len(found) != len(court) + len(libero):
            raise ValueError("Giocatore inesistente")
        if any(found[pid] not in FIELD_ROLES + "L" for pid in court + libero):
            raise ValueError("L'allenatore non va in campo")
        lineup = {"court": court, "libero": libero}
        if data.get("positions"):
            # court in ordine P1..P6: da qui l'app segue rotazioni e battuta
            if len(court) != 6:
                raise ValueError("Per le posizioni servono 6 giocatori in campo")
            if data.get("serve") not in ("us", "them"):
                raise ValueError("Chi batte per primo nel set?")
            lineup.update(positions=True, serve=data["serve"])
        event.players_json = json.dumps(lineup)
    elif kind == "opp_lineup":
        # formazione degli avversari: solo i numeri in campo, se lo scout vuole segnarli
        try:
            numbers = [int(n) for n in (data.get("numbers") or [])]
        except (TypeError, ValueError):
            raise ValueError("Numeri non validi")
        if len(numbers) > 6 or len(set(numbers)) != len(numbers) or any(not 0 <= n <= 99 for n in numbers):
            raise ValueError("Fino a 6 numeri diversi, da 0 a 99")
        lineup = {"numbers": numbers}
        if data.get("positions"):
            # in ordine P1..P6: l'app segue la loro rotazione (serve seguire anche le nostre posizioni)
            if len(numbers) != 6:
                raise ValueError("Per le posizioni servono i 6 numeri, da P1 a P6")
            lineup["positions"] = True
        event.players_json = json.dumps(lineup)
    else:
        if not state["has_lineup"] and not (kind == "card" and data.get("detail", "yellow") != "red"):
            raise ValueError(f"Prima indica chi parte in campo nel set {state['current_set']}")
        if kind == "timeout":
            caller = data.get("detail") or "coach"
            if caller not in TIMEOUT_CALLERS:
                raise ValueError("Chi ha chiamato il timeout?")
            event.detail = caller
            used = state["set_opp_timeouts"] if caller == "them" else state["set_timeouts"]
            if used >= MAX_TIMEOUTS:
                who = "Gli avversari hanno" if caller == "them" else "Abbiamo"
                raise ValueError(f"{who} già chiamato {MAX_TIMEOUTS} timeout in questo set")
            if caller == "player":
                event.player_id = player()
        elif kind == "sub":
            if state["set_subs"] >= MAX_SUBS:
                raise ValueError(f"Già fatti {MAX_SUBS} cambi in questo set")
            event.player_id, event.player_out_id = player(), player("player_out_id")
            if db.session.get(Player, event.player_id).role == "A":
                raise ValueError("L'allenatore non va in campo")
            if event.player_out_id not in state["court"]:
                raise ValueError("Chi esce deve essere in campo")
            if event.player_id in state["court"] or event.player_id in state["libero"]:
                raise ValueError("Chi entra è già in campo")
        elif kind == "rally":
            event.detail = data.get("detail")
            if event.detail not in RALLY:
                raise ValueError("Azione non valida")
            event.player_id = player()
            quality = data.get("quality")
            if quality not in (None, ""):
                if quality not in RALLY_QUALITY[event.detail]:
                    raise ValueError("Qualità non valida")
                event.quality = quality
        elif kind in ("reception", "defense"):
            event.player_id = player()
            if data.get("quality") not in QUALITY:
                raise ValueError("Qualità non valida: ++, + o -")
            event.quality = data["quality"]
        elif kind == "card":
            event.detail = data.get("detail") or "yellow"
            if event.detail not in CARDS:
                raise ValueError("Tipo di cartellino non valido")
            event.player_id = player()
        elif kind in ("point_us", "point_them"):
            detail = data.get("detail") or "unknown"
            if detail not in (POINT_US if kind == "point_us" else POINT_THEM):
                raise ValueError("Tipo di punto non valido")
            event.detail = detail
            # ace o battuta sbagliata senza giocatore: se si seguono le posizioni è di chi è in P1
            if detail in ("ace", "serve_error") and data.get("player_id") in (None, "") and state["server"]:
                data = {**data, "player_id": state["server"]}
            event.player_id = player(required=detail in PLAYER_NEEDED)
            if kind == "point_us" and detail == "opp_error":
                event.player_id = None
            if kind == "point_them" and detail == "opp_point":
                event.player_id = None
            # ace loro: il numero di chi batte per loro, se lo si segue
            if detail == "rec_error" and data.get("opp_number") in (None, "") and state.get("opp_server") is not None:
                event.opp_number = state["opp_server"]
        else:
            raise ValueError("Azione sconosciuta")
        _zones(event, data, kind, state)

    db.session.add(event)
    db.session.flush()
    return rebuild(match)


def _zones(event, data, kind, state):
    """Freccia sul campetto (facoltativa) per attacchi e battute nostri e attacchi loro: trascinata (punti liberi,
    da 0 a 1 sul campo) o, come prima, zona di partenza e di arrivo. Per gli attacchi loro anche il numero di chi
    ha attaccato. Il campetto acceso o spento lo decide la rotta; qui solo i controlli."""
    if not data.get("with_court"):
        return
    pair = (kind, event.detail)
    if pair not in OUR_ATTACKS and pair not in OUR_SERVES and pair != THEIR_ATTACK:
        return
    arrow = data.get("arrow")
    if arrow:
        try:
            coords = [float(arrow[k]) for k in ("fx", "fy", "tx", "ty")]
        except (KeyError, TypeError, ValueError):
            raise ValueError("Freccia non valida")
        if any(not ARROW_RANGE[0] <= c <= ARROW_RANGE[1] for c in coords):
            raise ValueError("Freccia fuori dal campetto")
        event.fx, event.fy, event.tx, event.ty = (round(c, 3) for c in coords)
        event.from_zone, event.to_zone = zone_of(event.fx, event.fy), zone_of(event.tx, event.ty)
    else:
        for key in ("from_zone", "to_zone"):
            value = data.get(key)
            if value in (None, ""):
                continue
            if int(value) not in ZONES:
                raise ValueError("Zona del campo non valida")
            setattr(event, key, int(value))
    if pair == THEIR_ATTACK and data.get("opp_number") not in (None, ""):
        number = int(data["opp_number"])
        if not 0 <= number <= 99:
            raise ValueError("Numero dell'avversario non valido")
        event.opp_number = number


def undo_last(match):
    last = ScoutEvent.query.filter_by(match_id=match.id).order_by(ScoutEvent.id.desc()).first()
    if not last:
        raise ValueError("Niente da annullare")
    db.session.delete(last)
    db.session.flush()
    return rebuild(match)
