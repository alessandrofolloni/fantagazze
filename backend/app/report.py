"""Riepilogo di una partita: tabellino completo, come sono arrivati i punti, set per set. Lo usano la pagina della
partita e il PDF scaricabile (link condivisibile, firmato, che non richiede l'accesso)."""
import hashlib
import json
import hmac
from collections import Counter

from flask import current_app
from fpdf import FPDF

from . import livescore
from .models import Player, iso

US_LABELS = {"attack": "Attacco", "ace": "Ace", "block": "Muro", "opp_error": "Errori loro", "unknown": "Non segnati"}
THEM_LABELS = {"opp_point": "Punti loro", "serve_error": "Nostri errori in battuta",
               "attack_error": "Nostri errori in attacco", "blocked": "Murate prese", "other_error": "Altri nostri errori",
               "penalty": "Cartellini rossi", "unknown": "Non segnati"}
# colonne del tabellino: chiave, titolo breve, titolo lungo
# Tabellino per fondamentale: (gruppo, [(chiave, titolo breve, titolo lungo)]). Lo stesso ordine nello scout,
# nel referto a mano, nel riepilogo e nel PDF. I "Tot" sono somme, le percentuali si calcolano.
GROUPS = [
    ("", [("sets_played", "Set", "Set giocati"), ("points", "Punti", "Punti totali (attacco + ace + muro)")]),
    ("Attacco", [("attack", "Punto", "Attacchi punto"), ("attacks_in_play", "In campo", "Attacchi rimasti in campo"),
                 ("attack_errors", "Errore", "Attacchi sbagliati"), ("blocked", "Murato", "Murate prese"),
                 ("attacks", "Tot", "Attacchi totali"), ("kill_pct", "% pt", "% di attacchi punto"),
                 ("attack_eff", "Eff.", "Efficienza in attacco")]),
    ("Battuta", [("aces", "Ace", "Ace"), ("serves_in_play", "In campo", "Battute in campo"),
                 ("serve_errors", "Errore", "Battute sbagliate"), ("serves", "Tot", "Battute totali")]),
    ("Muro", [("blocks", "Punto", "Muri punto")]),
    ("Altro", [("other_errors", "Errori", "Altri errori (invasioni, doppie…)")]),
]
# gruppi che compaiono solo se nello scout (o nel referto) ci sono quei dati
EXTRA_GROUPS = [
    ("Ricezione", [("rec_pp", "++", "Ricezioni perfette"), ("rec_p", "+", "Ricezioni buone"),
                   ("rec_m", "−", "Ricezioni scarse"), ("rec_err", "Err", "Errori in ricezione (ace loro)"),
                   ("rec_tot", "Tot", "Ricezioni totali"), ("rec_pos", "% pos", "% di ricezioni positive (++ e +)")]),
    ("Difesa", [("def_pp", "++", "Difese perfette"), ("def_p", "+", "Difese buone"),
                ("def_m", "−", "Difese scarse"), ("def_err", "Err", "Palloni non difesi"),
                ("def_tot", "Tot", "Difese totali"), ("def_pos", "% pos", "% di difese positive (++ e +)")]),
    ("Qualità", [("att_p", "Att +", "Attacchi in campo positivi"), ("att_m", "Att −", "Attacchi in campo negativi"),
                 ("att_cov", "Coperti", "Attacchi murati ma coperti"), ("srv_pp", "Batt ++", "Battute che tornano"),
                 ("srv_p", "Batt +", "Battute positive"), ("srv_m", "Batt −", "Battute facili")]),
]
EXTRA_KEYS = {"rec": ("pp", "p", "m", "err"), "def": ("pp", "p", "m", "err")}
COLUMNS = [(k, short, label) for _, cols in GROUPS for k, short, label in cols]
PERCENT = {"kill_pct", "attack_eff", "rec_pos", "def_pos"}  # colonne in percentuale: il totale è di squadra, non la somma
BAD = {"attack_errors", "blocked", "serve_errors", "other_errors"}  # in rosso quando non sono zero
# sotto queste soglie il numero è in rosso: efficienza uguale per tutti, % punto in attacco secondo il ruolo
EFFICIENCY_MIN = 28
KILL_MIN = {"O": 50, "S": 46, "C": 60}


def efficiency(attack, attack_errors, blocked, attacks_in_play, aces, serve_errors, serves_in_play):
    """Attacco: totale = punto + in campo + errore + murato; % punto = punto / totale;
    efficienza = (punto - errore - murato) / totale.
    Battuta: totale = ace + in campo + errore (l'efficienza in battuta non si usa).
    Senza tentativi il numero resta vuoto."""
    pct = lambda a, b: round(100 * a / b, 1) if b else None
    attacks = attack + attacks_in_play + attack_errors + blocked
    serves = aces + serves_in_play + serve_errors
    return {"attacks": attacks, "serves": serves, "kill_pct": pct(attack, attacks),
            "attack_eff": pct(attack - attack_errors - blocked, attacks)}


def extra_row(extra):
    """Ricezione, difesa e qualità di un giocatore: conteggi, totali e % positiva."""
    pct = lambda a, b: round(100 * a / b, 1) if b else None
    row = {k: extra.get(k, 0) for _, cols in EXTRA_GROUPS for k, _, _ in cols if not k.endswith(("_tot", "_pos"))}
    for f in ("rec", "def"):
        tot = sum(row[f"{f}_{q}"] for q in EXTRA_KEYS[f])
        row[f"{f}_tot"] = tot
        row[f"{f}_pos"] = pct(row[f"{f}_pp"] + row[f"{f}_p"], tot)
    return row


def stat_row(s):
    """Numeri di un giocatore in una partita, con totali e percentuali calcolati."""
    row = {"points": s.points, "attack": max(0, s.points - s.aces - s.blocks), "aces": s.aces, "blocks": s.blocks,
           "serve_errors": s.serve_errors or 0, "attack_errors": s.attack_errors or 0, "blocked": s.blocked or 0,
           "other_errors": s.other_errors or 0, "attacks_in_play": s.attacks_in_play or 0,
           "serves_in_play": s.serves_in_play or 0}
    row.update(efficiency(row["attack"], row["attack_errors"], row["blocked"], row["attacks_in_play"],
                          row["aces"], row["serve_errors"], row["serves_in_play"]))
    row.update(extra_row(json.loads(s.extra_json) if getattr(s, "extra_json", None) else {}))
    return row


def flags(row, role):
    """Quali numeri vanno in rosso."""
    low = lambda v, limit: v is not None and v < limit
    return {"attack_eff": low(row["attack_eff"], EFFICIENCY_MIN),
            "kill_pct": role in KILL_MIN and low(row["kill_pct"], KILL_MIN[role])}


def available(match):
    """Il riepilogo (e il PDF) c'è appena ci sono dei dati a partita iniziata: durante la partita è parziale."""
    return match.public_status in ("locked", "settled") and any(s.played for s in match.stats)


def finished(match):
    return match.sets_won == 3 or match.sets_lost == 3


def summary(match):
    stats = sorted((s for s in match.stats if s.played and s.player.role != "A"), key=lambda s: (-s.points, s.player.name))
    # senza attacchi/battute "in campo" segnati l'efficienza viene più alta del vero: lo dice una nota
    tracked = (any(s.attacks_in_play for s in stats),)
    players = [{
        "player_id": s.player_id, "name": s.player.name, "number": s.player.number, "role": s.player.role,
        "sets_played": s.sets_played, "sets_started": s.sets_started,
        "yellow_card": s.yellow_card, "red_card": s.red_card, **stat_row(s),
    } for s in stats]
    for p in players:
        p["flags"] = flags(p, p["role"])
    staff_cards = [{"name": s.player.name, "yellow_card": s.yellow_card, "red_card": s.red_card}
                   for s in match.stats if s.player.role == "A" and (s.yellow_card or s.red_card)]

    events = livescore.events_of(match)
    scouted = bool(events)
    per_set, total_us, total_them = [], Counter(), Counter()
    timeouts = opp_timeouts = None
    rotation_rows = []
    if scouted:
        state = livescore.replay(events)
        rotation_rows = rotations(state["rallies"], match)
        for i, b in enumerate(state["breakdown"]):
            if i < len(match.set_scores) and sum(match.set_scores[i]):
                per_set.append({"set": i + 1, "score": match.set_scores[i], "us": dict(b["us"]), "them": dict(b["them"])})
                total_us.update(b["us"])
                total_them.update(b["them"])
        timeouts, opp_timeouts = state["team_timeouts"], state["opp_timeouts"]
    sums = ("points", "attack", "attacks_in_play", "attack_errors", "blocked", "aces", "serves_in_play",
            "serve_errors", "blocks", "other_errors")
    totals = {k: sum(p[k] for p in players) for k in sums}
    totals.update(efficiency(totals["attack"], totals["attack_errors"], totals["blocked"], totals["attacks_in_play"],
                             totals["aces"], totals["serve_errors"], totals["serves_in_play"]))
    # ricezione, difesa e qualità: solo i gruppi con dei dati
    counts = [k for _, cols in EXTRA_GROUPS for k, _, _ in cols if not k.endswith(("_tot", "_pos"))]
    totals.update(extra_row({k: sum(p.get(k, 0) for p in players) for k in counts}))
    extra_groups = [(g, cols) for g, cols in EXTRA_GROUPS
                    if any(totals.get(k) for k, _, _ in cols if not k.endswith(("_tot", "_pos")))]
    all_groups = GROUPS + extra_groups
    return {
        "match": {"id": match.id, "opponent": match.opponent.name, "home": match.home, "starts_at": iso(match.starts_at),
                  "sets_won": match.sets_won, "sets_lost": match.sets_lost, "set_scores": match.set_scores},
        "scouted": scouted,
        "efficiency": {"attack": tracked[0], "min": EFFICIENCY_MIN,
                       "kill_min": {"Opposto": KILL_MIN["O"], "Schiacciatori": KILL_MIN["S"], "Centrali": KILL_MIN["C"]}},
        "columns": [{"key": k, "short": sh, "label": lab, "group": g} for g, cols in all_groups for k, sh, lab in cols],
        "groups": [{"label": g, "keys": [k for k, _, _ in cols]} for g, cols in all_groups],
        "extra_groups": [{"label": g, "cols": [{"key": k, "short": sh, "label": lab} for k, sh, lab in cols]}
                         for g, cols in extra_groups],
        "players": players,
        "totals": totals,
        "staff_cards": staff_cards,
        "points_for": sum(a for a, _ in match.set_scores) if match.set_scores else None,
        "points_against": sum(b for _, b in match.set_scores) if match.set_scores else None,
        "how_us": [{"label": US_LABELS.get(k, k), "count": v} for k, v in total_us.most_common()],
        "how_them": [{"label": THEM_LABELS.get(k, k), "count": v} for k, v in total_them.most_common()],
        "per_set": [{**s, "us": {US_LABELS.get(k, k): v for k, v in s["us"].items()},
                     "them": {THEM_LABELS.get(k, k): v for k, v in s["them"].items()}} for s in per_set],
        "subs": match.subs, "coach_timeouts": match.timeouts, "timeouts": timeouts, "opp_timeouts": opp_timeouts,
        "rotations": rotation_rows,
        "arrows": our_arrows(events, match),
        "opponents": opponent_summary(events) if events else None,
        "opp_report_url": opp_report_path(match) if events and has_opponent_data(events) else None,
    }


# ---------- rotazioni e direzioni d'attacco (scout con posizioni e campetto) ----------

def _setters(match):
    return {p.id for p in Player.query.filter_by(role="P")}


def rotations(rallies, match):
    """Punti fatti e subiti in ogni rotazione, indicata da dove sta il palleggiatore (P1..P6).
    Cambio palla = punti fatti quando battevano loro."""
    setters = _setters(match)
    rows = {}
    for r in rallies:
        if not r["court"]:
            continue
        pos = next((i + 1 for i, pid in enumerate(r["court"]) if pid in setters), None)
        if pos is None:
            continue
        row = rows.setdefault(pos, {"pos": f"P{pos}", "won": 0, "lost": 0, "receive": 0, "sideout": 0})
        row["won" if r["won"] else "lost"] += 1
        if r["serving"] == "them":
            row["receive"] += 1
            row["sideout"] += r["won"]
    out = []
    for pos in sorted(rows):
        row = rows[pos]
        row["sideout_pct"] = round(100 * row["sideout"] / row["receive"]) if row["receive"] else None
        out.append(row)
    return out


# (tipo, dettaglio) -> (fondamentale, esito) delle frecce nostre
OUTCOMES = {("point_us", "attack"): ("attack", "point"), ("rally", "attack"): ("attack", "in_play"),
            ("point_them", "attack_error"): ("attack", "error"), ("point_them", "blocked"): ("attack", "blocked"),
            ("point_us", "ace"): ("serve", "point"), ("rally", "serve"): ("serve", "in_play"),
            ("point_them", "serve_error"): ("serve", "error")}
OUTCOME_LABELS = {"point": "Punto", "in_play": "In campo", "error": "Errore", "blocked": "Murato"}
FUNDAMENTAL_LABELS = {"attack": "Attacchi", "serve": "Battute"}

# centro di ogni zona sul campetto (0-1 sul campo intero): sotto chi attacca (vista da sotto), sopra chi riceve
_ZONE_X_BOTTOM = {4: 1 / 6, 5: 1 / 6, 3: 0.5, 6: 0.5, 2: 5 / 6, 1: 5 / 6}
_ZONE_X_TOP = {2: 1 / 6, 1: 1 / 6, 3: 0.5, 6: 0.5, 4: 5 / 6, 5: 5 / 6}


def zone_center(zone, bottom):
    front = zone in (2, 3, 4)
    if bottom:
        return _ZONE_X_BOTTOM[zone], (0.5 + 1 / 12) if front else 0.8
    return _ZONE_X_TOP[zone], (0.5 - 1 / 12) if front else 0.2


def arrow_coords(e):
    """Freccia di un evento: quella trascinata, o il centro delle zone per le frecce segnate a zone."""
    if e.fx is not None:
        return {"fx": e.fx, "fy": e.fy, "tx": e.tx, "ty": e.ty}
    if e.from_zone and e.to_zone:
        (fx, fy), (tx, ty) = zone_center(e.from_zone, True), zone_center(e.to_zone, False)
        return {"fx": round(fx, 3), "fy": round(fy, 3), "tx": round(tx, 3), "ty": round(ty, 3)}
    return None


def our_arrows(events, match):
    """Frecce dei nostri attacchi e delle nostre battute segnate sul campetto."""
    picked = [(e, OUTCOMES[(e.kind, e.detail)], arrow_coords(e)) for e in events
              if (e.kind, e.detail) in OUTCOMES and e.player_id]
    picked = [x for x in picked if x[2]]
    names = {p.id: p.name for p in Player.query.filter(Player.id.in_({e.player_id for e, _, _ in picked}))}
    return [{"player_id": e.player_id, "name": names.get(e.player_id, ""), "set": e.set_no,
             "fundamental": fund, "outcome": outcome, **coords} for e, (fund, outcome), coords in picked]


def has_opponent_data(events):
    return any(e.kind == "opp_lineup" or e.opp_number is not None or
               (e.kind == "point_them" and e.detail == "opp_point" and (e.from_zone or e.fx is not None)) for e in events)


def opponent_summary(events):
    """Avversari: punti per numero di maglia (attacchi segnati) e frecce dei loro attacchi."""
    points = Counter()
    arrows = []
    total = 0
    for e in events:
        if e.kind == "point_them" and e.detail == "opp_point":
            total += 1
            if e.opp_number is not None:
                points[e.opp_number] += 1
            coords = arrow_coords(e)
            if coords:
                arrows.append({"number": e.opp_number, "set": e.set_no, **coords})
    if not (points or arrows):
        return None
    return {"total": total, "by_number": [{"number": n, "points": c} for n, c in points.most_common()],
            "arrows": arrows}


# ---------- link condivisibile ----------

def signature(match_id):
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, f"report:{match_id}".encode(), hashlib.sha256).hexdigest()[:20]


def report_path(match):
    return f"/api/matches/{match.id}/report.pdf?k={signature(match.id)}"


def opp_report_path(match):
    """Riepilogo degli avversari, in un PDF a parte (stessa firma del riepilogo nostro)."""
    return f"/api/matches/{match.id}/report-avversari.pdf?k={signature(match.id)}"


def valid(match_id, key):
    return hmac.compare_digest(signature(match_id), key or "")


# ---------- PDF ----------

BORDEAUX, GOLD, GREY = (122, 31, 43), (217, 168, 69), (110, 100, 102)


def _t(text):
    """I font base del PDF non hanno simboli speciali: li sostituisco."""
    return str(text).replace("·", "-").replace("’", "'").replace("–", "-").encode("latin-1", "replace").decode("latin-1")


class _Report(FPDF):
    footer_text = ""

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(*GREY)
        self.cell(0, 5, _t(f"{self.footer_text} - pagina {self.page_no()}"), align="C")


def pdf(match, team_name, league_name, logo_path=None):
    data = summary(match)
    m = data["match"]
    doc = _Report(format="A4")
    doc.footer_text = f"FantaGazze - {team_name}"
    doc.set_auto_page_break(True, margin=14)
    doc.add_page()
    doc.set_title(_t(f"{team_name} - {m['opponent']}"))

    # intestazione
    doc.set_fill_color(*BORDEAUX)
    doc.rect(0, 0, 210, 34, "F")
    if logo_path:
        try:
            doc.image(logo_path, x=10, y=4, h=26)
        except Exception:  # logo illeggibile: il PDF esce lo stesso
            pass
    doc.set_xy(40 if logo_path else 10, 7)
    doc.set_text_color(255, 255, 255)
    doc.set_font("Helvetica", "B", 17)
    vs = "vs" if m["home"] else "@"
    doc.cell(0, 9, _t(f"{team_name} {vs} {m['opponent']}"), new_x="LMARGIN", new_y="NEXT")
    doc.set_x(40 if logo_path else 10)
    doc.set_font("Helvetica", "", 10)
    when = match.starts_at.strftime("%d/%m/%Y")
    doc.cell(0, 6, _t(f"{league_name} - {when}"), new_x="LMARGIN", new_y="NEXT")
    doc.set_x(40 if logo_path else 10)
    doc.set_text_color(*GOLD)
    doc.set_font("Helvetica", "B", 12)
    sets = "  ".join(f"{a}-{b}" for a, b in m["set_scores"]) if m["set_scores"] else ""
    if finished(match):
        result = "Vinta" if m["sets_won"] == 3 else "Persa"
    else:
        result = "In corso (parziale)"
    doc.cell(0, 7, _t(f"{result} {m['sets_won'] or 0}-{m['sets_lost'] or 0}   {sets}"))
    doc.set_text_color(0, 0, 0)
    doc.set_y(40)

    def title(text):
        doc.ln(2)
        doc.set_font("Helvetica", "B", 12)
        doc.set_text_color(*BORDEAUX)
        doc.cell(0, 7, _t(text), new_x="LMARGIN", new_y="NEXT")
        doc.set_text_color(0, 0, 0)

    def table(headers, rows, widths, bold_last=False):
        doc.set_font("Helvetica", "B", 9)
        doc.set_fill_color(240, 232, 230)
        for h, w in zip(headers, widths):
            doc.cell(w, 7, _t(h), border="B", fill=True, align="C" if w < 30 else "L")
        doc.ln()
        doc.set_font("Helvetica", "", 9)
        for i, row in enumerate(rows):
            if bold_last and i == len(rows) - 1:
                doc.set_font("Helvetica", "B", 9)
            for v, w in zip(row, widths):
                doc.cell(w, 6, _t(v), border="B", align="C" if w < 30 else "L")
            doc.ln()

    # squadra
    title("Squadra")
    lines = []
    if data["points_for"] is not None:
        lines.append(f"Punti fatti {data['points_for']} - subiti {data['points_against']}")
    extra = []
    if data["subs"] is not None:
        extra.append(f"cambi {data['subs']}")
    if data["timeouts"] is not None:
        extra.append(f"timeout nostri {data['timeouts']} (allenatore {data['coach_timeouts']}), loro {data['opp_timeouts']}")
    elif data["coach_timeouts"] is not None:
        extra.append(f"timeout allenatore {data['coach_timeouts']}")
    if extra:
        lines.append(", ".join(extra).capitalize())
    for c in data["staff_cards"]:
        cards = " e ".join(x for x, on in (("giallo", c["yellow_card"]), ("rosso", c["red_card"])) if on)
        lines.append(f"Allenatore {c['name']}: cartellino {cards}")
    doc.set_font("Helvetica", "", 10)
    for line in lines:
        doc.cell(0, 6, _t(line), new_x="LMARGIN", new_y="NEXT")

    if data["how_us"] or data["how_them"]:
        title("Come sono arrivati i punti")
        us = data["how_us"]
        them = data["how_them"]
        rows = [[(us[i]["label"] if i < len(us) else ""), (us[i]["count"] if i < len(us) else ""),
                 (them[i]["label"] if i < len(them) else ""), (them[i]["count"] if i < len(them) else "")]
                for i in range(max(len(us), len(them)))]
        table(["Nostri punti", "", "Punti loro", ""], rows, [62, 22, 72, 22])

    # tabellino per fondamentale: riga dei gruppi, poi le colonne; in rosso i numeri sotto soglia
    title("Tabellino giocatori")
    fmt = lambda k, v: "" if v is None else (f"{v:g}%".replace(".", ",") if k in PERCENT else v)
    name_w, num_w, col_w, card_w = 6, 28, 9.2, 8
    doc.set_fill_color(240, 232, 230)
    doc.set_font("Helvetica", "B", 6.5)
    doc.cell(num_w + name_w, 5, "", fill=True)
    for label, cols in GROUPS:
        doc.set_text_color(*BORDEAUX)
        doc.cell(col_w * len(cols), 5, _t(label), border="LR" if label else "", fill=True, align="C")
    doc.cell(card_w, 5, "", fill=True)
    doc.ln()
    doc.set_text_color(0, 0, 0)
    doc.cell(name_w, 5, "#", border="B", fill=True, align="C")
    doc.cell(num_w, 5, "Giocatore", border="B", fill=True)
    for k, short, _ in COLUMNS:
        doc.cell(col_w, 5, _t({"In campo": "Campo"}.get(short, short)), border="B", fill=True, align="C")
    doc.cell(card_w, 5, "Cart.", border="B", fill=True, align="C")
    doc.ln()
    rows = [(p, p.get("flags") or {}) for p in data["players"]]
    t = data["totals"]
    rows.append(({**t, "number": "", "name": "Totale", "sets_played": "", "yellow_card": False, "red_card": False}, {}))
    for i, (p, red) in enumerate(rows):
        doc.set_font("Helvetica", "B" if i == len(rows) - 1 else "", 7)
        doc.cell(name_w, 5, _t(p["number"] if p["number"] is not None else ""), border="B", align="C")
        doc.cell(num_w, 5, _t(p["name"][:20]), border="B")
        for k, _, _ in COLUMNS:
            v = p.get(k)
            is_red = red.get(k) or (k in BAD and i < len(rows) - 1 and v)
            doc.set_text_color(*((200, 30, 30) if is_red else (0, 0, 0)))
            doc.cell(col_w, 5, _t(fmt(k, v)), border="B", align="C")
        doc.set_text_color(0, 0, 0)
        cards = ("G" if p["yellow_card"] else "") + ("R" if p["red_card"] else "")
        doc.cell(card_w, 5, cards, border="B", align="C")
        doc.ln()
    doc.set_font("Helvetica", "", 7.5)
    doc.set_text_color(*GREY)
    eff = data["efficiency"]
    legend = ("Punti = attacchi punto + ace + muri. Attacco: Tot = punto + in campo + errore + murato; "
              "% pt = punto / Tot; Eff. = (punto - errore - murato) / Tot. Battuta: Tot = ace + in campo + errore. "
              f"In rosso gli errori, l'efficienza sotto il {eff['min']}% e la % punto sotto "
              + ", ".join(f"{v}% ({k.lower()})" for k, v in eff["kill_min"].items()) + ".")
    if not eff["attack"]:
        legend += " Senza attacchi 'in campo' segnati l'efficienza risulta più alta del vero."
    doc.multi_cell(0, 3.8, _t(legend), new_x="LMARGIN", new_y="NEXT")
    doc.set_text_color(0, 0, 0)

    if data["rotations"]:
        title("Rotazioni (dove parte il palleggiatore)")
        rows = [[r["pos"], r["won"], r["lost"], f"{r['sideout']}/{r['receive']}",
                 "" if r["sideout_pct"] is None else f"{r['sideout_pct']}%"] for r in data["rotations"]]
        table(["Rotazione", "Fatti", "Subiti", "Cambi palla", "%"], rows, [34, 22, 22, 28, 22])

    for fund, heading in (("attack", "Direzioni d'attacco"), ("serve", "Direzioni delle battute")):
        arrows = [a for a in data["arrows"] if a.get("fundamental", "attack") == fund]
        if not arrows:
            continue
        title(heading)
        _legend(doc)
        by_player = {}
        for a in arrows:
            by_player.setdefault(a["name"], []).append(a)
        _court_grid(doc, [("Tutti", arrows)] + sorted(by_player.items()), lambda a: OUTCOME_COLORS[a["outcome"]])

    # ricezione, difesa e qualità (solo se segnate)
    if data.get("extra_groups"):
        title("Ricezione, difesa e qualità")
        cols = [(g["label"], c) for g in data["extra_groups"] for c in g["cols"]]
        cw = min(12.0, (190 - 36) / max(1, len(cols)))
        doc.set_font("Helvetica", "B", 6.5)
        doc.set_fill_color(240, 232, 230)
        doc.cell(36, 5, "", fill=True)
        for g in data["extra_groups"]:
            doc.set_text_color(*BORDEAUX)
            doc.cell(cw * len(g["cols"]), 5, _t(g["label"]), border="LR", fill=True, align="C")
        doc.set_text_color(0, 0, 0)
        doc.ln()
        doc.cell(36, 5, "Giocatore", border="B", fill=True)
        for _, c in cols:
            doc.cell(cw, 5, _t(c["short"].replace("−", "-")), border="B", fill=True, align="C")
        doc.ln()
        rows = list(data["players"]) + [{**data["totals"], "name": "Totale"}]
        for n, prow in enumerate(rows):
            doc.set_font("Helvetica", "B" if n == len(rows) - 1 else "", 7)
            doc.cell(36, 5, _t(prow["name"][:22]), border="B")
            for _, c in cols:
                v = prow.get(c["key"])
                doc.cell(cw, 5, _t(fmt(c["key"], v) if v is not None else ""), border="B", align="C")
            doc.ln()

    # set per set
    if data["per_set"]:
        title("Set per set")
        for s in data["per_set"]:
            doc.set_font("Helvetica", "B", 10)
            doc.cell(0, 6, _t(f"{s['set']}° set: {s['score'][0]}-{s['score'][1]}"), new_x="LMARGIN", new_y="NEXT")
            doc.set_font("Helvetica", "", 9)
            us = ", ".join(f"{k} {v}" for k, v in s["us"].items())
            them = ", ".join(f"{k} {v}" for k, v in s["them"].items())
            doc.multi_cell(0, 5, _t(f"Nostri punti: {us or '-'}"), new_x="LMARGIN", new_y="NEXT")
            doc.multi_cell(0, 5, _t(f"Punti loro: {them or '-'}"), new_x="LMARGIN", new_y="NEXT")

    if not data["scouted"]:
        doc.ln(2)
        doc.set_font("Helvetica", "I", 9)
        doc.multi_cell(0, 5, _t("Partita refertata a mano: il tabellino c'è tutto; mancano solo il dettaglio set per set e come sono arrivati i punti, che si hanno con lo scout punto per punto."), new_x="LMARGIN", new_y="NEXT")

    return bytes(doc.output())


# ---------- campetto con le frecce ----------

OUTCOME_COLORS = {"point": (40, 150, 70), "in_play": (120, 120, 120), "error": (200, 30, 30), "blocked": (230, 130, 0)}
# colonna (da sinistra, vista dall'alto del foglio) di ogni zona, per chi attacca dal basso e per chi sta in alto
_COL_BOTTOM = {4: 0, 3: 1, 2: 2, 5: 0, 6: 1, 1: 2}
_COL_TOP = {2: 0, 3: 1, 4: 2, 1: 0, 6: 1, 5: 2}


def zone_point(zone, bottom, x, y_net, w):
    """Centro di una zona: metà campo in basso (chi attacca) o in alto. Ogni metà è un quadrato w x w."""
    col = (_COL_BOTTOM if bottom else _COL_TOP)[zone]
    depth = w / 6 if zone in (2, 3, 4) else 2 * w / 3  # prima linea (3 m) vicino alla rete, seconda (6 m) dietro
    return x + w / 6 + col * w / 3, y_net + depth if bottom else y_net - depth


def _court(doc, x, y, w, arrows, color, label):
    """Campo visto dall'alto: chi attacca sta sotto. Frecce dalla zona di partenza a quella di arrivo."""
    doc.set_font("Helvetica", "B", 7.5)
    doc.set_text_color(0, 0, 0)
    doc.set_xy(x, y)
    doc.cell(w, 4, _t(f"{label} ({len(arrows)})"), align="C")
    top = y + 5
    y_net = top + w
    doc.set_draw_color(150, 150, 150)
    doc.set_line_width(0.2)
    doc.set_fill_color(247, 241, 232)
    doc.rect(x, top, w, 2 * w, "DF")
    for k in (1, 2):  # colonne delle zone, solo come guida
        doc.line(x + k * w / 3, top, x + k * w / 3, top + 2 * w)
    doc.line(x, y_net - w / 3, x + w, y_net - w / 3)  # linee dei 3 metri
    doc.line(x, y_net + w / 3, x + w, y_net + w / 3)
    doc.set_line_width(0.6)
    doc.set_draw_color(40, 40, 40)
    doc.line(x - 1, y_net, x + w + 1, y_net)  # rete
    doc.set_line_width(0.35)
    clamp = lambda v: min(max(v, -0.04), 1.04)  # fuori dalle linee di poco: resta nel disegno
    for a in arrows:
        x1, y1 = x + clamp(a["fx"]) * w, top + clamp(a["fy"]) * 2 * w
        x2, y2 = x + clamp(a["tx"]) * w, top + clamp(a["ty"]) * 2 * w
        rgb = color(a)
        doc.set_draw_color(*rgb)
        doc.set_fill_color(*rgb)
        doc.line(x1, y1, x2, y2)
        _arrow_head(doc, x1, y1, x2, y2)
    doc.set_draw_color(0, 0, 0)
    doc.set_line_width(0.2)


def _arrow_head(doc, x1, y1, x2, y2, size=1.6):
    import math
    ang = math.atan2(y2 - y1, x2 - x1)
    left = (x2 - size * math.cos(ang - 0.45), y2 - size * math.sin(ang - 0.45))
    right = (x2 - size * math.cos(ang + 0.45), y2 - size * math.sin(ang + 0.45))
    doc.polygon([(x2, y2), left, right], style="F")


def _court_grid(doc, items, color, w=34, per_row=4):
    """Un campetto per ogni gruppo di frecce, in griglia; va a pagina nuova quando non c'è posto."""
    gap = (190 - per_row * w) / (per_row - 1)
    height = 2 * w + 9
    for i, (label, arrows) in enumerate(items):
        col = i % per_row
        if col == 0:
            if doc.get_y() + height > doc.h - 16:
                doc.add_page()
            row_y = doc.get_y()
        _court(doc, 10 + col * (w + gap), row_y, w, arrows, color, label)
        if col == per_row - 1 or i == len(items) - 1:
            doc.set_xy(10, row_y + height)


def _legend(doc):
    doc.set_font("Helvetica", "", 8)
    for key, label in OUTCOME_LABELS.items():
        doc.set_fill_color(*OUTCOME_COLORS[key])
        y = doc.get_y()
        doc.rect(doc.get_x(), y + 1.5, 3, 3, "F")
        doc.set_x(doc.get_x() + 4)
        doc.cell(22, 6, _t(label))
    doc.ln(7)


def pdf_opponents(match, team_name, league_name):
    """Riepilogo degli avversari: punti per numero e direzioni dei loro attacchi (se lo scout li ha segnati)."""
    opp = opponent_summary(livescore.events_of(match)) or {"total": 0, "by_number": [], "arrows": []}
    doc = _Report(format="A4")
    doc.footer_text = f"FantaGazze - {team_name} - avversari"
    doc.set_auto_page_break(True, margin=14)
    doc.add_page()
    doc.set_title(_t(f"{match.opponent.name} - riepilogo avversari"))
    doc.set_fill_color(*GREY)
    doc.rect(0, 0, 210, 28, "F")
    doc.set_xy(10, 6)
    doc.set_text_color(255, 255, 255)
    doc.set_font("Helvetica", "B", 16)
    doc.cell(0, 9, _t(f"Avversari: {match.opponent.name}"), new_x="LMARGIN", new_y="NEXT")
    doc.set_font("Helvetica", "", 10)
    vs = "vs" if match.home else "@"
    doc.cell(0, 6, _t(f"{team_name} {vs} {match.opponent.name} - {league_name} - {match.starts_at:%d/%m/%Y}"),
             new_x="LMARGIN", new_y="NEXT")
    doc.set_text_color(0, 0, 0)
    doc.set_y(34)

    doc.set_font("Helvetica", "B", 12)
    doc.set_text_color(*BORDEAUX)
    doc.cell(0, 7, _t("Punti loro per numero di maglia"), new_x="LMARGIN", new_y="NEXT")
    doc.set_text_color(0, 0, 0)
    doc.set_font("Helvetica", "", 9)
    if opp["by_number"]:
        noted = sum(r["points"] for r in opp["by_number"])
        for r in opp["by_number"]:
            doc.cell(40, 6, _t(f"N. {r['number']}"), border="B")
            doc.cell(30, 6, _t(f"{r['points']} {'punto' if r['points'] == 1 else 'punti'}"), border="B",
                     new_x="LMARGIN", new_y="NEXT")
        doc.set_text_color(*GREY)
        doc.cell(0, 6, _t(f"Con il numero di maglia: {noted} su {opp['total']} punti fatti dagli avversari (attacco, ace e altro)."),
                 new_x="LMARGIN", new_y="NEXT")
        doc.set_text_color(0, 0, 0)
    else:
        doc.cell(0, 6, _t("Nessun punto segnato con il numero dell'avversario."), new_x="LMARGIN", new_y="NEXT")

    if opp["arrows"]:
        doc.ln(3)
        doc.set_font("Helvetica", "B", 12)
        doc.set_text_color(*BORDEAUX)
        doc.cell(0, 7, _t("Direzioni dei loro attacchi vincenti"), new_x="LMARGIN", new_y="NEXT")
        doc.set_text_color(0, 0, 0)
        groups = {}
        for a in opp["arrows"]:
            groups.setdefault("Senza numero" if a["number"] is None else f"N. {a['number']}", []).append(a)
        _court_grid(doc, [("Tutti", opp["arrows"])] + sorted(groups.items()), lambda a: BORDEAUX)
    return bytes(doc.output())

