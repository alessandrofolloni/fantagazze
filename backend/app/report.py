"""Riepilogo di una partita: tabellino completo, come sono arrivati i punti, set per set. Lo usano la pagina della
partita e il PDF scaricabile (link condivisibile, firmato, che non richiede l'accesso)."""
import hashlib
import hmac
from collections import Counter

from flask import current_app
from fpdf import FPDF

from . import livescore
from .models import iso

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
COLUMNS = [(k, short, label) for _, cols in GROUPS for k, short, label in cols]
PERCENT = {"kill_pct", "attack_eff"}  # colonne in percentuale: il totale è di squadra, non la somma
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


def stat_row(s):
    """Numeri di un giocatore in una partita, con totali e percentuali calcolati."""
    row = {"points": s.points, "attack": max(0, s.points - s.aces - s.blocks), "aces": s.aces, "blocks": s.blocks,
           "serve_errors": s.serve_errors or 0, "attack_errors": s.attack_errors or 0, "blocked": s.blocked or 0,
           "other_errors": s.other_errors or 0, "attacks_in_play": s.attacks_in_play or 0,
           "serves_in_play": s.serves_in_play or 0}
    row.update(efficiency(row["attack"], row["attack_errors"], row["blocked"], row["attacks_in_play"],
                          row["aces"], row["serve_errors"], row["serves_in_play"]))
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
    if scouted:
        state = livescore.replay(events)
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
    return {
        "match": {"id": match.id, "opponent": match.opponent.name, "home": match.home, "starts_at": iso(match.starts_at),
                  "sets_won": match.sets_won, "sets_lost": match.sets_lost, "set_scores": match.set_scores},
        "scouted": scouted,
        "efficiency": {"attack": tracked[0], "min": EFFICIENCY_MIN,
                       "kill_min": {"Opposto": KILL_MIN["O"], "Schiacciatori": KILL_MIN["S"], "Centrali": KILL_MIN["C"]}},
        "columns": [{"key": k, "short": sh, "label": lab, "group": g} for g, cols in GROUPS for k, sh, lab in cols],
        "groups": [{"label": g, "keys": [k for k, _, _ in cols]} for g, cols in GROUPS],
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
    }


# ---------- link condivisibile ----------

def signature(match_id):
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, f"report:{match_id}".encode(), hashlib.sha256).hexdigest()[:20]


def report_path(match):
    return f"/api/matches/{match.id}/report.pdf?k={signature(match.id)}"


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
