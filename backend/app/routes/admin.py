import io
import secrets
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Blueprint, current_app, g, jsonify, request, send_file

from .. import ai_bets, currency, features, moderation, ledger, push, report, settlement, stickers
from ..auth import admin_required, superadmin_required
from ..generator import DEFAULT_COUNT, generate_options, load_history, odds_for, usage_estimate
from ..models import (ROLES, USAGES, Bet, BetOption, Match, Multiple, Opponent, Player, Prediction, Proposal,
                      PushSubscription, ScoutEvent, Transaction, User, db, utcnow)

bp = Blueprint("admin", __name__)


def _body():
    return request.get_json(silent=True) or {}


def _int_range(value, low, high, name):
    try:
        value = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name}: valore non valido")
    if not low <= value <= high:
        raise ValueError(f"{name} deve essere tra {low} e {high}")
    return value


def _generate(match, count):
    """Scommesse nuove. Di base le prepara il calcolo statistico (gratis); se c'è la chiave dell'AI le decide
    l'AI e il calcolo fa solo da riserva. Restituisce "ai", "calcolo" o "riserva" (AI attiva ma non ha risposto),
    oppure "spente" se l'admin ha spento le scommesse."""
    if not features.on("bets"):
        return "spente"
    source = "calcolo"
    if current_app.config["ANTHROPIC_API_KEY"]:
        try:
            ai_bets.generate(match, count)
            return "ai"
        except Exception:
            current_app.logger.exception("Generazione scommesse con l'AI fallita: uso il calcolo statistico")
            source = "riserva"
    generate_options(match, count=count, team_strength=current_app.config["TEAM_STRENGTH"])
    return source


def _bet_count(data):
    return _int_range(data.get("count") or DEFAULT_COUNT, 4, 40, "Numero di scommesse")


def _parse_dt(value):
    try:
        dt = datetime.fromisoformat(str(value))
    except ValueError:
        raise ValueError("Data e ora non valide")
    if dt.tzinfo:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


# ---------- Giocatori ----------

def _apply_player(player, data):
    if "name" in data:
        name = (data["name"] or "").strip()
        if not name:
            raise ValueError("Il nome è obbligatorio")
        moderation.check_text(name, "Il nome")
        player.name = name
    if "number" in data:
        player.number = _int_range(data["number"], 0, 99, "Numero") if data["number"] not in (None, "") else None
    if "role" in data:
        if data["role"] not in ROLES:
            raise ValueError("Ruolo non valido")
        player.role = data["role"]
    if "skill" in data:
        player.skill = _int_range(data["skill"], 1, 5, "Bravura")
    if "starter" in data:  # l'admin indica solo i titolari presunti; il resto lo impara l'app
        player.usage = "titolare" if data["starter"] else "rotazione"
    if "usage" in data:
        if data["usage"] not in USAGES:
            raise ValueError("Utilizzo non valido")
        player.usage = data["usage"]
    if "active" in data:
        player.active = bool(data["active"])
    if "absent" in data:
        player.absent = bool(data["absent"])


@bp.get("/players")
@admin_required
def list_players():
    players = Player.query.order_by(Player.active.desc(), Player.number, Player.name).all()
    history = load_history()
    return jsonify(players=[{**p.to_dict(), "estimate": usage_estimate(p, history)} for p in players])


@bp.post("/players")
@admin_required
def create_player():
    data = _body()
    player = Player(role="S", skill=3, usage="rotazione")
    _apply_player(player, {"name": "", **data})
    db.session.add(player)
    db.session.commit()
    return jsonify(player=player.to_dict()), 201


@bp.post("/players/bulk")
@admin_required
def create_players_bulk():
    """Rosa incollata come testo: una riga per giocatore, "numero nome ruolo" (numero e ruolo facoltativi)."""
    players = [_parse_roster_line(line, i) for i, line in enumerate((_body().get("text") or "").splitlines(), 1)
               if line.strip()]
    if not players:
        raise ValueError("Scrivi almeno un giocatore, uno per riga")
    db.session.add_all(players)
    db.session.commit()
    return jsonify(players=[p.to_dict() for p in players]), 201


ROLE_WORDS = {"p": "P", "palleggiatore": "P", "palleggio": "P", "alzatore": "P", "regista": "P",
              "o": "O", "opposto": "O", "s": "S", "schiacciatore": "S", "banda": "S", "martello": "S",
              "c": "C", "centrale": "C", "centro": "C", "l": "L", "libero": "L",
              "a": "A", "allenatore": "A", "coach": "A", "mister": "A"}
STARTER_WORDS = {"titolare", "tit", "*"}


def _parse_roster_line(line, n):
    words = line.replace(",", " ").replace(";", " ").replace("-", " ").replace("*", " * ").split()
    starter = any(w.lower() in STARTER_WORDS for w in words)
    words = [w for w in words if w.lower() not in STARTER_WORDS]
    number = None
    if words and words[0].lstrip("#").isdigit():
        number = _int_range(words.pop(0).lstrip("#"), 0, 99, f"Riga {n}: numero")
    role = "S"
    if len(words) > 1 and words[-1].lower() in ROLE_WORDS:
        role = ROLE_WORDS[words.pop().lower()]
    name = " ".join(words)
    if not name:
        raise ValueError(f"Riga {n}: manca il nome")
    usage = "titolare" if starter and role != "A" else "rotazione"
    return Player(name=name[:80], number=number, role=role, skill=3, usage=usage)


@bp.get("/setup")
@admin_required
def setup_status():
    """Cosa manca per partire, per la lista "primi passi" dell'admin."""
    return jsonify(
        players=Player.query.filter_by(active=True).count(),
        opponents=Opponent.query.count(),
        matches=Match.query.count(),
        published=Match.query.filter(Match.status != "draft").count(),
        users=User.query.count(),
        scorers=User.query.filter_by(is_scorer=True).count(),
    )


@bp.put("/players/<int:player_id>")
@admin_required
def update_player(player_id):
    player = db.get_or_404(Player, player_id)
    _apply_player(player, _body())
    db.session.commit()
    return jsonify(player=player.to_dict())


@bp.delete("/players/<int:player_id>")
@admin_required
def delete_player(player_id):
    """Elimina un giocatore dalla squadra per sempre: spariscono le sue statistiche, le sue figurine e gli scambi che
    lo riguardano. Le giocate ancora aperte sulle sue scommesse vengono rimborsate. Le azioni dello scout restano
    (il punteggio non cambia), senza il nome. Per chi ha solo smesso di giocare basta 'Togli dalla rosa'."""
    from ..models import ExpansionCard, ExtraCard, PlayerStat, ScoutEvent, Trade, UserExpansionCard, UserSticker, Wish, WishCard
    player = db.get_or_404(Player, player_id)
    options = BetOption.query.filter_by(player_id=player.id).all()
    settlement.drop_multiples_with(options, f"Multipla annullata: tolto {player.name} dalla squadra")
    for option in options:
        for bet in list(option.bets):
            if bet.status == "pending":
                ledger.move(bet.user, bet.stake, "refund", f"Giocatore eliminato: {option.label}")
            db.session.delete(bet)
        Proposal.query.filter_by(option_id=option.id).update({Proposal.option_id: None})
        db.session.delete(option)
    cards = [c.id for c in ExpansionCard.query.filter_by(player_id=player.id)]
    if cards:
        WishCard.query.filter(WishCard.card_id.in_(cards)).delete(synchronize_session=False)
        Trade.query.filter(Trade.give_card_id.in_(cards) | Trade.want_card_id.in_(cards)).delete(synchronize_session=False)
        UserExpansionCard.query.filter(UserExpansionCard.card_id.in_(cards)).delete(synchronize_session=False)
        ExpansionCard.query.filter(ExpansionCard.id.in_(cards)).delete(synchronize_session=False)
    PlayerStat.query.filter_by(player_id=player.id).delete()
    UserSticker.query.filter_by(player_id=player.id).delete()
    Wish.query.filter_by(player_id=player.id).delete()
    ExtraCard.query.filter_by(player_id=player.id).update({ExtraCard.player_id: None})  # resta una figurina extra, senza giocatore
    User.query.filter_by(player_id=player.id).update({User.player_id: None})
    Trade.query.filter((Trade.give_player_id == player.id) | (Trade.want_player_id == player.id)).delete(synchronize_session=False)
    ScoutEvent.query.filter_by(player_id=player.id).update({ScoutEvent.player_id: None})
    Proposal.query.filter_by(player_id=player.id).update({Proposal.player_id: None})
    db.session.delete(player)
    db.session.commit()
    return jsonify(ok=True)


# ---------- Figurine: foto, avatar e maglia ----------

@bp.post("/players/<int:player_id>/photo")
@admin_required
def player_photo(player_id):
    """Foto del giocatore, già ritagliata sul mezzo busto: diventa l'avatar della figurina. ready=True: avatar già
    pronto (per esempio fatto con un'AI esterna con la nostra maglia), usato così com'è."""
    player = db.get_or_404(Player, player_id)
    data = _body()
    image, raw = stickers.decode_image(data.get("image"))
    stickers.save_avatar(player, image, raw, ready=bool(data.get("ready")))
    db.session.commit()
    return jsonify(player=player.to_dict())


@bp.delete("/players/<int:player_id>/photo")
@admin_required
def player_photo_delete(player_id):
    player = db.get_or_404(Player, player_id)
    stickers.remove_avatar(player)
    db.session.commit()
    return jsonify(player=player.to_dict())


@bp.get("/jerseys")
@admin_required
def jerseys():
    images = stickers.jersey_images()
    return jsonify(jerseys={k: {"title": t, "image_url": f"/media/{images[k]}" if k in images else None}
                            for k, t in stickers.JERSEYS.items()})


@bp.post("/jerseys/<kind>")
@admin_required
def jersey_upload(kind):
    """Foto della maglia da gioco (casa o trasferta): diventa la figurina diamante, rarissima nelle bustine."""
    image, raw = stickers.decode_image(_body().get("image"))
    stickers.save_jersey(kind, image, raw)
    db.session.commit()
    return jerseys()


@bp.delete("/jerseys/<kind>")
@admin_required
def jersey_delete(kind):
    """Toglie la foto: la maglia smette di uscire nelle bustine (chi l'ha trovata la tiene)."""
    from ..models import Setting
    row = db.session.get(Setting, f"jersey_{kind}")
    if row:
        db.session.delete(row)
        db.session.commit()
    return jerseys()


# ---------- Figurine extra ----------

def _extra_dict(c):
    return {"id": c.id, "kind": c.kind, "title": c.title, "label": c.label, "pct": c.pct, "active": c.active, "player_id": c.player_id,
            "image_url": f"/media/{c.image}" if c.image else None}


def _apply_extra(card, data):
    from .. import moderation
    if "title" in data:
        title = (data.get("title") or "").strip()
        if not 2 <= len(title) <= 40:
            raise ValueError("Il nome della figurina deve avere tra 2 e 40 caratteri")
        moderation.check_text(title, "Il nome")
        card.title = title
    if "label" in data:
        label = (data.get("label") or "").strip()[:30]
        moderation.check_text(label, "La scritta")
        card.label = label
    if "pct" in data:
        try:
            pct = float(data["pct"])
        except (TypeError, ValueError):
            raise ValueError("La probabilità deve essere un numero")
        if not 0 <= pct <= stickers.MAX_JERSEY_PCT:
            raise ValueError(f"La probabilità va da 0 a {stickers.MAX_JERSEY_PCT}%")
        card.pct = pct
    if "active" in data:
        card.active = bool(data["active"])
    if "player_id" in data:
        pid = data["player_id"]
        card.player_id = None if pid in (None, "") else db.get_or_404(Player, pid).id


@bp.get("/extras")
@admin_required
def list_extras():
    from ..models import ExtraCard
    cards = ExtraCard.query.order_by(ExtraCard.id).all()
    return jsonify(extras=[_extra_dict(c) for c in cards], max=stickers.MAX_EXTRAS, max_icons=stickers.MAX_ICONS,
                   max_pct=stickers.MAX_JERSEY_PCT)


@bp.post("/extras")
@admin_required
def create_extra():
    """Nuova figurina extra (come le maglie diamante) o carta Icon (kind="icon": solo nome e avatar): poi si carica
    l'immagine e comincia a uscire nelle bustine."""
    from ..models import ExtraCard
    data = _body()
    kind = "icon" if data.get("kind") == "icon" else "extra"
    limit = stickers.MAX_ICONS if kind == "icon" else stickers.MAX_EXTRAS
    if ExtraCard.query.filter_by(kind=kind).count() >= limit:
        raise ValueError(f"Al massimo {limit} {'carte Icon' if kind == 'icon' else 'figurine extra'}: togline una")
    card = ExtraCard(title="", pct=0.3 if kind == "icon" else 0.5, kind=kind)
    if kind == "icon":
        data = {k: v for k, v in data.items() if k not in ("label", "player_id")}  # il nome e l'avatar bastano
        _apply_extra(card, data)
    else:
        _apply_extra(card, {"label": "Extra", **data})
    db.session.add(card)
    db.session.commit()
    return jsonify(extra=_extra_dict(card)), 201


@bp.put("/extras/<int:card_id>")
@admin_required
def update_extra(card_id):
    from ..models import ExtraCard
    card = db.get_or_404(ExtraCard, card_id)
    _apply_extra(card, _body())
    db.session.commit()
    return jsonify(extra=_extra_dict(card))


@bp.post("/extras/<int:card_id>/image")
@admin_required
def extra_image(card_id):
    from ..models import ExtraCard
    card = db.get_or_404(ExtraCard, card_id)
    image, raw = stickers.decode_image(_body().get("image"))
    stickers.save_extra_image(card, image)
    db.session.commit()
    return jsonify(extra=_extra_dict(card))


@bp.delete("/extras/<int:card_id>")
@admin_required
def delete_extra(card_id):
    """Elimina la figurina: sparisce anche dagli album di chi l'aveva trovata."""
    from ..models import ExtraCard, UserExtraCard
    card = db.get_or_404(ExtraCard, card_id)
    UserExtraCard.query.filter_by(card_id=card.id).delete()
    db.session.delete(card)
    db.session.commit()
    return jsonify(ok=True)


# ---------- Avversari ----------

@bp.get("/opponents")
@admin_required
def list_opponents():
    return jsonify(opponents=[o.to_dict() for o in Opponent.query.order_by(Opponent.name)])


@bp.post("/opponents")
@admin_required
def create_opponent():
    data = _body()
    name = (data.get("name") or "").strip()
    if not name:
        raise ValueError("Il nome è obbligatorio")
    if Opponent.query.filter_by(name=name).first():
        raise ValueError("Avversario già presente")
    opponent = Opponent(name=name, strength=_int_range(data.get("strength", 3), 1, 5, "Forza"))
    db.session.add(opponent)
    db.session.commit()
    return jsonify(opponent=opponent.to_dict()), 201


@bp.put("/opponents/<int:opponent_id>")
@admin_required
def update_opponent(opponent_id):
    opponent = db.get_or_404(Opponent, opponent_id)
    data = _body()
    if "name" in data and data["name"].strip():
        opponent.name = data["name"].strip()
    if "strength" in data:
        opponent.strength = _int_range(data["strength"], 1, 5, "Forza")
    db.session.commit()
    return jsonify(opponent=opponent.to_dict())


# ---------- Partite ----------

def _match_admin(match):
    return {
        **match.to_dict(),
        "options": [{**o.to_dict(admin=True), "bets_count": len(o.bets),
                     "staked": sum(b.stake for b in o.bets)} for o in match.options],
        "stats": [s.to_dict() for s in match.stats],
        "report_url": report.report_path(match) if report.available(match) else None,
    }


@bp.get("/matches")
@admin_required
def list_matches():
    rows = Match.query.order_by(Match.starts_at.desc()).all()
    return jsonify(matches=[{**m.to_dict(), "options": len(m.options)} for m in rows])


@bp.get("/matches/<int:match_id>")
@admin_required
def get_match(match_id):
    match = db.get_or_404(Match, match_id)
    final = match.sets_won is not None and settlement.is_final(match.sets_won, match.sets_lost)
    return jsonify(match=_match_admin(match), preview=settlement.preview(match) if final else {})


@bp.post("/matches")
@admin_required
def create_match():
    data = _body()
    opponent = db.session.get(Opponent, int(data.get("opponent_id") or 0))
    if not opponent:
        raise ValueError("Scegli un avversario")
    match = Match(opponent=opponent, starts_at=_parse_dt(data.get("starts_at")), home=bool(data.get("home", True)),
                  venue=(data.get("venue") or "").strip()[:120] or None, address=(data.get("address") or "").strip()[:200] or None,
                  in_calendar=True)  # una partita nuova entra subito nel calendario di tutti
    db.session.add(match)
    db.session.flush()
    # le quote si generano su richiesta (generate=false): così il calendario si riempie senza scommesse; senza il campo
    # si comporta come prima (quote subito)
    source = _generate(match, _bet_count(data)) if data.get("generate", True) else None
    db.session.commit()
    return jsonify(match=_match_admin(match), source=source), 201


@bp.get("/venue-hints")
@admin_required
def venue_hints():
    """Palestra e indirizzo dell'ultima partita simile (in casa: l'ultima in casa; in trasferta: l'ultima con lo stesso
    avversario), per precompilare il modulo di una partita nuova."""
    home = request.args.get("home") != "0"
    opponent_id = request.args.get("opponent_id", type=int)
    q = Match.query.filter(Match.venue.isnot(None), Match.is_test.is_(False), Match.home.is_(home))
    if not home:
        q = q.filter(Match.opponent_id == (opponent_id or 0))
    last = q.order_by(Match.starts_at.desc()).first()
    return jsonify(venue=last.venue if last else "", address=last.address if last else "")


TEST_OPPONENT = "Avversario di prova"


@bp.post("/matches/test")
@admin_required
def create_test_match():
    """Partita finta già iniziata, per provare lo scout: niente scommesse, la vedono solo admin e scout,
    non si chiude e non entra nelle statistiche. Quando hai finito di provare la elimini."""
    opponent = Opponent.query.filter_by(name=TEST_OPPONENT).first()
    if not opponent:
        opponent = Opponent(name=TEST_OPPONENT, strength=3)
        db.session.add(opponent)
    match = Match(opponent=opponent, starts_at=utcnow() - timedelta(minutes=1), home=True, status="locked",
                  is_test=True)
    db.session.add(match)
    db.session.commit()
    return jsonify(match=_match_admin(match)), 201


@bp.put("/matches/<int:match_id>")
@admin_required
def update_match(match_id):
    match = db.get_or_404(Match, match_id)
    data = _body()
    # palestra e indirizzo si possono correggere sempre; il resto solo finché le scommesse non sono chiuse
    if "venue" in data:
        match.venue = (data.get("venue") or "").strip()[:120] or None
    if "address" in data:
        match.address = (data.get("address") or "").strip()[:200] or None
    if "in_calendar" in data:
        match.in_calendar = bool(data["in_calendar"])
    if match.status not in ("draft", "open"):
        if set(data) <= {"venue", "address", "in_calendar"}:
            db.session.commit()
            return jsonify(match=_match_admin(match))
        raise ValueError("Partita già chiusa alle scommesse")
    if "starts_at" in data:
        match.starts_at = _parse_dt(data["starts_at"])
    if "home" in data:
        match.home = bool(data["home"])
    if "opponent_id" in data and match.status == "draft":
        match.opponent = db.get_or_404(Opponent, int(data["opponent_id"]))
    db.session.commit()
    return jsonify(match=_match_admin(match))


@bp.delete("/matches/<int:match_id>")
@admin_required
def delete_match(match_id):
    """Elimina una partita inserita male, anche pubblicata o in corso: chi aveva giocato riceve indietro la puntata,
    e spariscono scommesse, scout e proposte. Una giornata già chiusa e pagata non si elimina."""
    match = db.get_or_404(Match, match_id)
    if match.status == "settled":
        raise ValueError("La giornata è già chiusa e pagata: per correggere i punti usa Utenti → Punti ±")
    refunded = settlement.drop_multiples_with(match.options, "Multipla annullata: partita eliminata")
    Prediction.query.filter_by(match_id=match.id).delete()
    for option in match.options:
        for bet in list(option.bets):
            if bet.status == "pending":
                ledger.move(bet.user, bet.stake, "refund", f"Partita eliminata: {option.label}")
                refunded += 1
            db.session.delete(bet)
    Proposal.query.filter_by(match_id=match.id).delete()
    ScoutEvent.query.filter_by(match_id=match.id).delete()
    db.session.delete(match)
    db.session.commit()
    return jsonify(ok=True, refunded=refunded)


@bp.post("/matches/<int:match_id>/generate")
@admin_required
@features.required("bets")
def regenerate(match_id):
    """Nuove scommesse al posto di quelle attuali: in bozza, o pubblicata finché non è iniziata.
    Chi aveva già giocato riceve indietro la puntata."""
    match = db.get_or_404(Match, match_id)
    if not (match.status == "draft" or match.accepting_bets):
        raise ValueError("Le scommesse si rigenerano solo prima dell'inizio della partita")
    refunded = settlement.drop_multiples_with([o for o in match.options if not o.proposed_by_id],
                                              "Multipla annullata: scommesse cambiate dall'admin")
    for option in match.options:
        if option.proposed_by_id:
            continue  # le giocate proposte dagli utenti non si toccano
        for bet in list(option.bets):
            ledger.move(bet.user, bet.stake, "refund", f"Scommesse cambiate dall'admin: {option.label}")
            db.session.delete(bet)
            refunded += 1
    db.session.flush()
    source = _generate(match, _bet_count(_body()))
    db.session.commit()
    return jsonify(match=_match_admin(match), refunded=refunded, source=source)


@bp.post("/matches/<int:match_id>/options")
@admin_required
@features.required("bets")
def add_option(match_id):
    """Scommessa scritta a mano (per eventi che le statistiche non coprono): quota scelta da te, esito vero o falso
    deciso a fine partita. Si aggiunge in bozza e anche a partita aperta, finché non inizia."""
    match = db.get_or_404(Match, match_id)
    if match.status not in ("draft", "open") or (match.status == "open" and not match.accepting_bets):
        raise ValueError("Le scommesse a mano si aggiungono in bozza o prima dell'inizio della partita")
    data = _body()
    label = (data.get("label") or "").strip()
    if not label:
        raise ValueError("Scrivi il testo della scommessa")
    odds = float(data.get("odds") or 0)
    if not 1.01 <= odds <= 50:
        raise ValueError("La quota deve essere tra 1.01 e 50")
    match.options.append(BetOption(template="custom", label=label, odds=round(odds, 2), probability=None))
    db.session.commit()
    return jsonify(match=_match_admin(match)), 201


@bp.put("/options/<int:option_id>")
@admin_required
def update_option(option_id):
    """In bozza si cambiano testo e quota. Dopo la pubblicazione, finché la giornata non è chiusa, si può
    ancora correggere la quota (per esempio una quota sballata): chi l'aveva già giocata, anche in multipla,
    riceve indietro la puntata, così nessuno resta con la quota vecchia."""
    option = db.get_or_404(BetOption, option_id)
    match = option.match
    if match.status in ("settled", "cancelled"):
        raise ValueError("La giornata è chiusa: le quote non si cambiano più")
    data = _body()
    published = match.status != "draft"
    if not published and "label" in data and data["label"].strip():
        option.label = data["label"].strip()
    refunded = 0
    if "odds" in data:
        try:
            odds = round(float(data["odds"]), 2)
        except (TypeError, ValueError):
            raise ValueError("Scrivi la quota come numero, per esempio 4.50")
        if not 1.01 <= odds <= 50:
            raise ValueError("La quota deve essere tra 1.01 e 50")
        if published and odds != option.odds:
            refunded = settlement.drop_multiples_with([option], f"Multipla annullata: quota cambiata per «{option.label}»")
            for bet in list(option.bets):
                ledger.move(bet.user, bet.stake, "refund", f"Quota cambiata dall'admin: {option.label}")
                db.session.delete(bet)
                refunded += 1
        option.odds = odds
    db.session.commit()
    return jsonify(option=option.to_dict(admin=True), match=_match_admin(match), refunded=refunded)


@bp.delete("/options/<int:option_id>")
@admin_required
def delete_option(option_id):
    """In bozza si tolgono liberamente; una giocata proposta da un utente si può togliere anche dopo la
    pubblicazione, finché la partita non è iniziata: chi l'aveva giocata viene rimborsato."""
    option = db.get_or_404(BetOption, option_id)
    match = option.match
    if match.status != "draft" and not (option.proposed_by_id and match.accepting_bets):
        raise ValueError("Le scommesse si modificano solo in bozza")
    settlement.drop_multiples_with([option], f"Multipla annullata: tolta «{option.label}»")
    for bet in list(option.bets):
        ledger.move(bet.user, bet.stake, "refund", f"Scommessa tolta dall'admin: {option.label}")
        db.session.delete(bet)
    Proposal.query.filter_by(option_id=option.id).update({Proposal.option_id: None})
    db.session.delete(option)
    db.session.commit()
    return jsonify(ok=True)


@bp.post("/matches/<int:match_id>/publish")
@admin_required
def publish(match_id):
    match = db.get_or_404(Match, match_id)
    if match.status != "draft":
        raise ValueError("Partita già pubblicata")
    if match.is_test:
        raise ValueError("È una partita di prova: non si pubblica")
    if not match.options and features.on("bets"):
        raise ValueError("Nessuna scommessa da pubblicare")
    match.status = "open"
    db.session.commit()
    push.match_published(match)
    return jsonify(match=_match_admin(match))


@bp.post("/matches/<int:match_id>/lock")
@admin_required
def lock(match_id):
    match = db.get_or_404(Match, match_id)
    if match.status != "open":
        raise ValueError("La partita non è aperta")
    match.status = "locked"
    db.session.commit()
    return jsonify(match=_match_admin(match))


@bp.put("/matches/<int:match_id>/result")
@admin_required
def save_result(match_id):
    match = db.get_or_404(Match, match_id)
    if match.status not in ("open", "locked", "settled"):
        raise ValueError("Puoi refertare solo partite pubblicate")
    data = _body()
    if match.status == "settled" and not data.get("correct_settled"):
        raise ValueError("La giornata è già chiusa: conferma la correzione del referto")
    settlement.save_result(match, int(data.get("sets_won", -1)), int(data.get("sets_lost", -1)),
                           data.get("stats") or [], data.get("set_scores") or None)
    for field, high in (("subs", 30), ("timeouts", 10)):  # facoltativi: servono per le scommesse sul coach
        if data.get(field) not in (None, ""):
            setattr(match, field, _int_range(data[field], 0, high, "Cambi" if field == "subs" else "Timeout"))
    if match.status == "open":
        match.status = "locked"
    db.session.commit()
    return jsonify(match=_match_admin(match), preview=settlement.preview(match))


@bp.post("/matches/<int:match_id>/resettle")
@admin_required
def resettle(match_id):
    """Dopo aver corretto il referto di una giornata chiusa: ricalcola esiti e punti (solo le differenze)."""
    match = db.get_or_404(Match, match_id)
    if match.is_test:
        raise ValueError("È una partita di prova")
    changes = settlement.resettle(match, _body().get("overrides") or {})
    if features.on("stickers"):
        stickers.grant_for_wins(match)  # chi ora ha una giocata vinta in più riceve la sua bustina
        stickers.propose_totw(match)  # se non è ancora confermato, si ricalcola col referto nuovo
    db.session.commit()
    return jsonify(match=_match_admin(match), preview=settlement.preview(match), changes=changes)


@bp.post("/matches/<int:match_id>/settle")
@admin_required
def settle(match_id):
    match = db.get_or_404(Match, match_id)
    if match.is_test:
        raise ValueError("È una partita di prova: non si chiude, eliminala quando hai finito")
    settlement.settle(match, _body().get("overrides") or {}, current_app.config["MATCH_BONUS"])
    totw = stickers.propose_totw(match) if features.on("stickers") else None
    db.session.commit()
    push.match_settled(match)
    if totw and not totw.confirmed_at:
        admins = [u.id for u in User.query.filter_by(is_admin=True)]
        push.send(admins, "🌟 Team of the Week da confermare",
                  " e ".join(c.player.name for c in totw.cards) + ": confermali in Admin → Espansioni", "/admin/espansioni")
    return jsonify(match=_match_admin(match))


@bp.post("/matches/<int:match_id>/cancel")
@admin_required
def cancel(match_id):
    match = db.get_or_404(Match, match_id)
    settlement.cancel(match)
    db.session.commit()
    return jsonify(match=_match_admin(match))


# ---------- Utenti ----------

@bp.get("/users")
@admin_required
def list_users():
    users = User.query.order_by(User.name).all()
    counts = Counter(dict(db.session.query(Bet.user_id, db.func.count()).group_by(Bet.user_id).all()))
    counts.update(dict(db.session.query(Multiple.user_id, db.func.count()).group_by(Multiple.user_id).all()))
    return jsonify(users=[{**u.to_dict(), "bets": counts.get(u.id, 0)} for u in users])


# ---------- Espansioni a tempo limitato ----------

def _date(value, label):
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        raise ValueError(f"{label}: data non valida (AAAA-MM-GG)")


def _apply_expansion(exp, data):
    from ..stickers import THEMES
    if "name" in data:
        name = (data.get("name") or "").strip()
        if not name:
            raise ValueError("Dai un nome all'espansione")
        exp.name = name[:60]
    if "theme" in data:
        if data["theme"] not in THEMES:
            raise ValueError("Tema non valido")
        exp.theme = data["theme"]
    if "starts_on" in data:
        exp.starts_on = _date(data["starts_on"], "Inizio")
    if "ends_on" in data:
        exp.ends_on = _date(data["ends_on"], "Fine")
    if "active" in data:
        exp.active = bool(data["active"])
    if "packs_per_day" in data:
        exp.packs_per_day = _int_range(data["packs_per_day"], 0, 10, "Bustine al giorno")
    if "cards_per_pack" in data:
        exp.cards_per_pack = _int_range(data["cards_per_pack"], 1, 10, "Carte per bustina")
    if "drop_pct" in data:
        exp.drop_pct = _int_range(data["drop_pct"], 0, 100, "% nelle bustine normali")
    if "force" in data:
        if data["force"] not in (None, "", "open", "closed"):
            raise ValueError("Scelta non valida")
        exp.force = data["force"] or None
    if exp.starts_on and exp.ends_on and exp.ends_on < exp.starts_on:
        raise ValueError("La fine viene prima dell'inizio")


@bp.get("/expansions")
@admin_required
def list_expansions():
    from ..models import Expansion
    from ..stickers import THEMES, expansion_dict
    exps = Expansion.query.order_by(Expansion.starts_on.desc(), Expansion.id.desc()).all()
    done = {e.match_id for e in exps if e.kind == "totw"}
    settled = Match.query.filter(Match.status == "settled", Match.is_test.is_(False)).order_by(Match.starts_at.desc()).limit(10)
    matches = [{"id": m.id, "label": f"vs {m.opponent.name} ({m.sets_won}-{m.sets_lost})", "has_totw": m.id in done,
                "players": [s.player_id for s in m.stats if s.played]}
               for m in settled]
    return jsonify(expansions=[expansion_dict(e, admin=True) for e in exps], themes=THEMES, totw_matches=matches)


@bp.post("/totw")
@admin_required
def propose_totw():
    """Propone (o ricalcola, se non è ancora confermato) il Team of the Week di una partita chiusa."""
    from ..stickers import expansion_dict
    match = db.get_or_404(Match, int(_body().get("match_id") or 0))
    if match.status != "settled":
        raise ValueError("Il Team of the Week si fa a giornata chiusa")
    ids = _body().get("player_ids")
    exp = stickers.set_totw(match, ids) if ids else stickers.propose_totw(match)
    if not exp:
        raise ValueError("Nel referto non c'è nessuno che ha giocato")
    db.session.commit()
    return jsonify(expansion=expansion_dict(exp, admin=True))


@bp.post("/expansions/<int:exp_id>/publish")
@admin_required
def publish_totw(exp_id):
    """Conferma il Team of the Week: da ora si trova nelle bustine normali, fino all'inizio della partita dopo."""
    from ..models import Expansion
    from ..stickers import expansion_dict
    exp = db.get_or_404(Expansion, exp_id)
    first = not exp.confirmed_at
    stickers.publish_totw(exp)
    db.session.commit()
    if first:
        names = " e ".join(c.player.name for c in exp.cards)
        push.send(None, "🌟 Team of the Week", f"{names}: carte speciali nelle bustine fino alla prossima partita",
                  "/bustine")
    return jsonify(expansion=expansion_dict(exp, admin=True))


@bp.post("/expansions")
@admin_required
def create_expansion():
    """Nuova espansione: nome, tema, date e i giocatori delle carte (con un titolo facoltativo per ognuna)."""
    from ..models import Expansion, ExpansionCard
    from ..stickers import expansion_dict
    data = _body()
    exp = Expansion(name="", theme="speciale")
    _apply_expansion(exp, {"theme": "speciale", **data})
    if not exp.starts_on or not exp.ends_on:
        raise ValueError("Servono le date di inizio e fine")
    ids = [int(x) for x in (data.get("player_ids") or [])]
    players = {p.id: p for p in Player.query.filter(Player.id.in_(ids))} if ids else {}
    if not players or len(players) != len(set(ids)):
        raise ValueError("Scegli i giocatori delle carte")
    titles = data.get("titles") or {}
    for pid in dict.fromkeys(ids):
        exp.cards.append(ExpansionCard(player_id=pid, title=(titles.get(str(pid)) or "").strip()[:40]))
    db.session.add(exp)
    db.session.commit()
    return jsonify(expansion=expansion_dict(exp, admin=True)), 201


@bp.put("/expansions/<int:exp_id>")
@admin_required
def update_expansion(exp_id):
    from ..models import Expansion
    from ..stickers import expansion_dict
    exp = db.get_or_404(Expansion, exp_id)
    _apply_expansion(exp, _body())
    db.session.commit()
    return jsonify(expansion=expansion_dict(exp, admin=True))


@bp.delete("/expansions/<int:exp_id>")
@admin_required
def delete_expansion(exp_id):
    """Si cancella solo se nessuno ha ancora trovato una sua carta; altrimenti la si sospende."""
    from ..models import Expansion, ExpansionCard, Pack, UserExpansionCard, WishCard
    exp = db.get_or_404(Expansion, exp_id)
    ids = [c.id for c in exp.cards]
    if ids and UserExpansionCard.query.filter(UserExpansionCard.card_id.in_(ids)).count():
        raise ValueError("Qualcuno ha già trovato delle carte: invece di cancellarla, sospendila")
    Pack.query.filter_by(expansion_id=exp.id, opened_at=None).delete()
    if ids:
        WishCard.query.filter(WishCard.card_id.in_(ids)).delete(synchronize_session=False)
    db.session.delete(exp)
    db.session.commit()
    return jsonify(ok=True)


@bp.put("/expansions/<int:exp_id>/cards/<int:card_id>")
@admin_required
def update_expansion_card(exp_id, card_id):
    """Titolo e immagine speciale di una carta (l'immagine come gli avatar pronti: sfondo tolto da solo)."""
    from ..models import ExpansionCard
    from ..stickers import expansion_dict
    card = db.get_or_404(ExpansionCard, card_id)
    if card.expansion_id != exp_id:
        raise ValueError("Carta inesistente")
    data = _body()
    if "title" in data:
        card.title = (data.get("title") or "").strip()[:40]
    if data.get("image"):
        image, raw = stickers.decode_image(data["image"])
        stickers.save_expansion_image(card, image, raw)
    if data.get("remove_image"):
        card.image = None
    db.session.commit()
    return jsonify(expansion=expansion_dict(card.expansion, admin=True))


@bp.post("/expansions/<int:exp_id>/cards")
@admin_required
def add_expansion_card(exp_id):
    """Aggiunge una carta a un'espansione già creata (anche in corso)."""
    from ..models import Expansion, ExpansionCard
    from ..stickers import expansion_dict
    exp = db.get_or_404(Expansion, exp_id)
    data = _body()
    player = db.session.get(Player, int(data.get("player_id") or 0))
    if not player:
        raise ValueError("Scegli il giocatore")
    exp.cards.append(ExpansionCard(player_id=player.id, title=(data.get("title") or "").strip()[:40]))
    db.session.commit()
    return jsonify(expansion=expansion_dict(exp, admin=True)), 201


@bp.delete("/expansions/<int:exp_id>/cards/<int:card_id>")
@admin_required
def delete_expansion_card(exp_id, card_id):
    """Toglie una carta, solo se nessuno l'ha ancora trovata."""
    from ..models import ExpansionCard, UserExpansionCard, WishCard
    from ..stickers import expansion_dict
    card = db.get_or_404(ExpansionCard, card_id)
    if card.expansion_id != exp_id:
        raise ValueError("Carta inesistente")
    if UserExpansionCard.query.filter_by(card_id=card.id).count():
        raise ValueError("Qualcuno ha già trovato questa carta: non si può togliere")
    exp = card.expansion
    WishCard.query.filter_by(card_id=card.id).delete()
    db.session.delete(card)
    db.session.commit()
    return jsonify(expansion=expansion_dict(exp, admin=True))


@bp.post("/stickers/gift")
@superadmin_required
def sticker_gift():
    """Bustine in regalo: a uno o più account (user_ids) o a tutti (all=True), count bustine a testa."""
    from ..models import Pack
    data = _body()
    count = _int_range(data.get("count", 1), 1, 20, "Numero di bustine")
    if data.get("all"):
        users = User.query.all()
    else:
        ids = [int(x) for x in (data.get("user_ids") or [])]
        users = User.query.filter(User.id.in_(ids)).all() if ids else []
    if not users:
        raise ValueError("Scegli a chi regalarle")
    note = (data.get("note") or "").strip()[:120] or "Regalo dell'admin"
    for u in users:
        for _ in range(count):
            db.session.add(Pack(user_id=u.id, reason="gift", note=note))
    db.session.commit()
    what = f"{count} {'bustina' if count == 1 else 'bustine'}"
    push.send([u.id for u in users], "🎁 Bustine in regalo", f"Hai ricevuto {what} di figurine: {note}", "/bustine")
    return jsonify(ok=True, users=len(users), packs=count * len(users))


@bp.post("/users/<int:user_id>/reset-password")
@admin_required
def reset_password(user_id):
    user = db.get_or_404(User, user_id)
    temp = secrets.token_urlsafe(6)
    user.set_password(temp)
    db.session.commit()
    return jsonify(temporary_password=temp)


@bp.post("/users/<int:user_id>/adjust")
@admin_required
def adjust(user_id):
    user = db.get_or_404(User, user_id)
    data = _body()
    amount = int(data.get("amount") or 0)
    if not amount:
        raise ValueError("Indica quanti punti aggiungere o togliere")
    if user.balance + amount < 0:
        raise ValueError("Il saldo non può andare sotto zero")
    ledger.move(user, amount, "adjust", (data.get("note") or "Rettifica admin").strip()[:200])
    db.session.commit()
    return jsonify(user=user.to_dict())


@bp.delete("/users/<int:user_id>")
@admin_required
def delete_user(user_id):
    """Elimina un account e tutti i suoi dati: giocate, multiple, movimenti, figurine, bustine, scambi…
    Le giornate già chiuse restano com'erano; la classifica semplicemente non lo mostra più."""
    from ..models import Feedback, MultipleLeg, Pack, ScoutEvent, Trade, UserExpansionCard, UserSticker, Wish, WishCard
    user = db.get_or_404(User, user_id)
    if user.id == g.user.id:
        raise ValueError("Non puoi eliminare te stesso")
    multi_ids = [m.id for m in Multiple.query.filter_by(user_id=user.id)]
    if multi_ids:
        MultipleLeg.query.filter(MultipleLeg.multiple_id.in_(multi_ids)).delete(synchronize_session=False)
    for model in (Multiple, Bet, Prediction, PushSubscription, Transaction, Proposal, Feedback, Pack, UserSticker,
                  UserExpansionCard, Wish, WishCard):
        model.query.filter_by(user_id=user.id).delete(synchronize_session=False)
    Trade.query.filter((Trade.from_user_id == user.id) | (Trade.to_user_id == user.id)).delete(synchronize_session=False)
    BetOption.query.filter_by(proposed_by_id=user.id).update({BetOption.proposed_by_id: None})
    ScoutEvent.query.filter_by(user_id=user.id).update({ScoutEvent.user_id: None})
    db.session.delete(user)
    db.session.commit()
    return jsonify(ok=True)


@bp.post("/users/<int:user_id>/admin")
@admin_required
def toggle_admin(user_id):
    user = db.get_or_404(User, user_id)
    if user.id == g.user.id:
        raise ValueError("Non puoi togliere i permessi a te stesso")
    user.is_admin = bool(_body().get("is_admin"))
    db.session.commit()
    return jsonify(user=user.to_dict())


@bp.post("/users/<int:user_id>/scorer")
@admin_required
def toggle_scorer(user_id):
    user = db.get_or_404(User, user_id)
    user.is_scorer = bool(_body().get("is_scorer"))
    db.session.commit()
    return jsonify(user=user.to_dict())


@bp.post("/users/<int:user_id>/player")
@admin_required
def link_player(user_id):
    """Collega l'utente alla sua scheda della rosa (o la scollega con null). Un giocatore ha un solo utente."""
    user = db.get_or_404(User, user_id)
    value = _body().get("player_id")
    if value in (None, ""):
        user.player_id = None
    else:
        player = db.get_or_404(Player, int(value))
        if player.role == "A":
            raise ValueError("L'allenatore non ha le statistiche da giocatore")
        taken = User.query.filter(User.player_id == player.id, User.id != user.id).first()
        if taken:
            raise ValueError(f"La scheda di {player.name} è già collegata a {taken.name}")
        user.player_id = player.id
    db.session.commit()
    return jsonify(user=user.to_dict())


@bp.get("/packs")
@admin_required
def pack_settings():
    return jsonify(hours=stickers.pack_hours(), min=stickers.MIN_PACK_HOURS)


@bp.put("/packs")
@admin_required
def update_pack_settings():
    """Ogni quante ore arriva la bustina regalata (minimo 6)."""
    stickers.set_pack_hours(_body().get("hours"))
    return pack_settings()


@bp.get("/pack-config")
@admin_required
def pack_config_get():
    cfg = stickers.pack_config()
    return jsonify(cards=cfg["cards"], odds=cfg["odds"], default=[list(o) for o in stickers.DEFAULT_SLOT_ODDS],
                   max_cards=stickers.MAX_PACK_CARDS, rarities=[label for _, label, _ in stickers.RARITIES],
                   jersey_pct=stickers.jersey_pct(), jersey_default=round(stickers.JERSEY_DROP_PCT, 2),
                   jersey_max=stickers.MAX_JERSEY_PCT)


@bp.put("/pack-config")
@admin_required
def pack_config_set():
    """Quante carte ha una bustina e con che probabilità esce ogni rarità, carta per carta. `reset: true` torna ai valori di base."""
    data = _body()
    if data.get("reset"):
        stickers.set_pack_config(0, None)
        stickers.set_jersey_pct(None)
    else:
        stickers.set_pack_config(int(data.get("cards") or 0), data.get("odds") or [])
        if "jersey_pct" in data:
            stickers.set_jersey_pct(data["jersey_pct"])
    return pack_config_get()


@bp.get("/backup")
@admin_required
def backup():
    """Copia del database da scaricare (solo SQLite). Fatta con l'API di backup: è coerente anche se l'app
    sta scrivendo."""
    uri = current_app.config["SQLALCHEMY_DATABASE_URI"]
    if not uri.startswith("sqlite:///"):
        raise ValueError("Il backup da qui funziona solo con il database SQLite")
    import sqlite3
    import tempfile

    src = sqlite3.connect(uri.removeprefix("sqlite:///"))
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        dst = sqlite3.connect(tmp.name)
    src.backup(dst)
    dst.close()
    src.close()
    data = Path(tmp.name).read_bytes()
    Path(tmp.name).unlink()
    name = f"fantagazze-backup-{datetime.now():%Y%m%d-%H%M}.db"
    return send_file(io.BytesIO(data), mimetype="application/octet-stream", as_attachment=True, download_name=name)


@bp.get("/odds")
@admin_required
def odds_preview():
    """Quota suggerita per una probabilità (utile per le scommesse scritte a mano)."""
    p = float(request.args.get("p", 0.5))
    return jsonify(odds=odds_for(min(0.99, max(0.01, p))))


@bp.get("/features")
@admin_required
def get_features():
    return jsonify(features=features.get())


@bp.put("/features")
@admin_required
def set_features():
    """Accende o spegne scommesse, scout e campetto. Spegnere non cancella niente: riaccendendo torna tutto com'era."""
    data = {k: bool(v) for k, v in _body().items() if k in features.DEFAULTS}
    return jsonify(features=features.update(data))


# ---------- Nome dei punti e moneta ----------

@bp.get("/currency")
@admin_required
def currency_get():
    return jsonify(currency=currency.get())


@bp.put("/currency")
@admin_required
def currency_set():
    currency.set_name(_body().get("name"))
    db.session.commit()
    return currency_get()


@bp.post("/currency/image")
@admin_required
def currency_image():
    """Immagine dentro la moneta (anche la prima figurina azzurra): si ritaglia quadrata al centro."""
    image, raw = stickers.decode_image(_body().get("image"))
    currency.set_coin(image)
    db.session.commit()
    return currency_get()


@bp.delete("/currency/image")
@admin_required
def currency_image_delete():
    currency.clear_coin()
    db.session.commit()
    return currency_get()
