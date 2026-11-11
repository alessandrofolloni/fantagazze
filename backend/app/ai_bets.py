"""Scommesse e quote di ogni partita decise da Claude, ogni volta da capo.

L'AI riceve rosa, statistiche vere, risultati recenti e com'è andata con le scommesse delle giornate prima
(quali sono uscite, quali no, quanto sono state giocate) e propone un set nuovo con le sue probabilità.
La quota è sempre 0,95 / probabilità, come per tutte le scommesse.

Ogni scommessa è legata, se possibile, a un modello calcolabile (giocatore + soglia): così a fine partita
l'esito si decide da solo dal referto. Quelle libere ("custom") le decide l'admin, e sono poche.
"""
import json

import anthropic
from flask import current_app

from .generator import TEMPLATES, load_history, odds_for, usage_estimate
from .models import BetOption, Match, Player, db
from .proposals import MODEL, P_HIGH, P_LOW, TEMPLATE_HELP

MAX_CUSTOM = 4  # giocate libere per partita: l'esito lo decide l'admin, meglio non esagerare
RECENT_MATCHES = 4

SYSTEM = """Sei il bookmaker di un fantacalcio di pallavolo tra amici (solo punti finti, niente soldi). \
Per la prossima partita della squadra prepari le scommesse con le loro probabilità.

Come lavorare:
- Ragiona sui dati: forza delle squadre, campo, chi gioca davvero e quanto rende (statistiche vere per set), \
risultati recenti e scommesse delle giornate prima (quali sono uscite, quali no). Aggiorna le stime: se \
una scommessa è uscita troppo facilmente, alza la soglia; se nessuno l'ha mai presa, cambiala.
- Ogni giornata deve essere diversa: niente copie delle scommesse recenti, cambia soglie, giocatori e temi.
- Almeno una scommessa per ogni giocatore della rosa e per l'allenatore, poi un buon numero di scommesse \
di squadra e sul risultato.
- Probabilità realistiche tra 0.05 e 0.90, con un mix: qualcuna facile, molte medie, qualcuna rara che \
paga tanto. Niente scommesse certe o impossibile.
- Usa i modelli calcolabili ogni volta che puoi ("template" + "player" con il nome esatto della rosa + \
"threshold" con il numero N, 0 se non serve): così l'esito si calcola da solo. Al massimo {max_custom} \
scommesse "custom" (libere), solo se verificabili in modo oggettivo a fine partita.
- "label" in italiano corretto, breve, al presente, nello stile: "Rossi fa almeno 3 ace", \
"Vinciamo il primo set", "Il coach Bruno chiama almeno 2 timeout".
- "why": una frase che spiega la stima (per l'admin)."""


def _schema():
    bet = {
        "type": "object",
        "properties": {
            "label": {"type": "string"},
            "template": {"type": "string", "enum": [*TEMPLATE_HELP, "custom"]},
            "player": {"type": "string"},
            "threshold": {"type": "integer"},
            "probability": {"type": "number"},
            "why": {"type": "string"},
        },
        "required": ["label", "template", "player", "threshold", "probability", "why"],
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {"bets": {"type": "array", "items": bet}},
        "required": ["bets"],
        "additionalProperties": False,
    }


def _context(match):
    cfg = current_app.config
    history = load_history(exclude_match_id=match.id)
    roster = []
    for p in Player.query.filter_by(active=True, absent=False).order_by(Player.number, Player.name):
        h = history.get(p.id) or {}
        sets = h.get("sets") or 0
        per_set = (lambda k: round(h.get(k, 0) / sets, 2)) if sets else (lambda k: None)
        roster.append({
            "nome": p.name, "numero": p.number, "ruolo": p.role,
            "titolare_presunto_admin": p.usage == "titolare",
            "titolare_secondo_i_dati": p.role != "A" and usage_estimate(p, history)["starter"],
            "partite_giocate": h.get("played", 0), "su_partite": h.get("matches", 0),
            "per_set": None if not sets else {"punti_attacco": per_set("attack"), "ace": per_set("aces"),
                                             "muri": per_set("blocks"), "battute_sbagliate": per_set("serve_errors")},
        })
    coach = history.get("coach") or {}
    recent = (Match.query.filter(Match.status == "settled", Match.id != match.id)
              .order_by(Match.starts_at.desc()).limit(RECENT_MATCHES).all())
    return {
        "squadra": cfg["TEAM_NAME"],
        "campionato": cfg["LEAGUE_NAME"],
        "forza_nostra_1_5": cfg["TEAM_STRENGTH"],
        "partita": {"avversario": match.opponent.name, "forza_avversario_1_5": match.opponent.strength,
                    "in_casa": match.home},
        "ruoli": "P palleggiatore, O opposto, S schiacciatore, C centrale, L libero, A allenatore",
        "rosa": roster,
        "allenatore_medie_per_set": {
            "cambi": round(coach["subs"] / coach["subs_sets"], 2) if coach.get("subs_sets") else None,
            "timeout": round(coach["timeouts"] / coach["timeouts_sets"], 2) if coach.get("timeouts_sets") else None,
        },
        "giornate_recenti": [{
            "avversario": m.opponent.name, "forza": m.opponent.strength, "in_casa": m.home,
            "risultato": f"{m.sets_won}-{m.sets_lost}", "set": m.set_scores,
            "scommesse": [{"testo": o.label, "quota": o.odds, "esito": o.outcome, "giocate": len(o.bets)}
                          for o in m.options],
        } for m in recent],
        "modelli_calcolabili": TEMPLATE_HELP,
    }


def ask_claude(match, count):
    """Chiede a Claude `count` scommesse. Restituisce la lista grezza dello schema."""
    client = anthropic.Anthropic(api_key=current_app.config["ANTHROPIC_API_KEY"], timeout=300, max_retries=1)
    # risposta lunga (30 scommesse ragionate): in streaming per non rischiare il timeout della richiesta
    with client.messages.stream(
        model=MODEL,
        max_tokens=32000,
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": _schema()}},
        system=SYSTEM.format(max_custom=MAX_CUSTOM),
        messages=[{"role": "user", "content": (
            f"Prepara {count} scommesse per questa partita.\n\n"
            f"{json.dumps(_context(match), ensure_ascii=False)}"
        )}],
    ) as stream:
        response = stream.get_final_message()
    if response.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"risposta dell'AI non utilizzabile ({response.stop_reason})")
    return json.loads(next(b.text for b in response.content if b.type == "text"))["bets"]


def clean(match, bets, count):
    """Controlla le scommesse dell'AI: giocatori esistenti, soglie, probabilità, doppioni, poche libere."""
    players = {p.name.lower(): p for p in Player.query.filter_by(active=True, absent=False)}
    kept = {o.label.lower() for o in match.options if o.proposed_by_id}  # le proposte dei compagni restano
    out, custom = [], 0
    for b in bets:
        template = b.get("template") or "custom"
        if template not in TEMPLATES and template != "custom":
            template = "custom"
        player = None
        if TEMPLATES.get(template, {}).get("scope") == "player":
            player = players.get((b.get("player") or "").strip().lower())
            if not player:
                continue  # giocatore che non è in rosa: scommessa senza senso
        kind = TEMPLATES.get(template, {}).get("kind")
        threshold = int(b.get("threshold") or 0) if kind in ("min", "max") else None
        label = " ".join((b.get("label") or "").split())[:200]
        p = float(b.get("probability") or 0)
        if not label or label.lower() in kept or not P_LOW <= p <= P_HIGH:
            continue
        if template == "custom":
            if custom >= MAX_CUSTOM:
                continue
            custom += 1
        kept.add(label.lower())
        out.append({"template": template, "player_id": player.id if player else None, "threshold": threshold,
                    "label": label, "probability": round(p, 4), "odds": odds_for(p),
                    "note": " ".join((b.get("why") or "").split())[:200]})
        if len(out) >= count:
            break
    return out


def generate(match, count):
    """Sostituisce le scommesse generate con quelle dell'AI. Restituisce quante ne ha create."""
    bets = clean(match, ask_claude(match, count), count)
    if len(bets) < max(4, count // 2):
        raise RuntimeError(f"l'AI ha proposto solo {len(bets)} scommesse valide")
    kept = [o for o in match.options if o.proposed_by_id]
    for option in match.options:
        if not option.proposed_by_id:
            db.session.delete(option)
    match.options = kept + [BetOption(**b) for b in bets]
    return len(bets)

