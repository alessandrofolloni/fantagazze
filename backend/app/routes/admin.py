import io
import secrets
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Blueprint, current_app, g, jsonify, request, send_file

from .. import ai_bets, features, ledger, push, report, settlement, stickers
from ..auth import admin_required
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
    match = Match(opponent=opponent, starts_at=_parse_dt(data.get("starts_at")), home=bool(data.get("home", True)))
    db.session.add(match)
    db.session.flush()
    source = _generate(match, _bet_count(data))
    db.session.commit()
    return jsonify(match=_match_admin(match), source=source), 201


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
    if match.status not in ("draft", "open"):
        raise ValueError("Partita già chiusa alle scommesse")
    data = _body()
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
    """Scommessa scritta a mano: l'esito lo decide l'admin a fine partita."""
    match = db.get_or_404(Match, match_id)
    if match.status != "draft":
        raise ValueError("Le scommesse si modificano solo in bozza")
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
    db.session.commit()
    return jsonify(match=_match_admin(match), preview=settlement.preview(match), changes=changes)


@bp.post("/matches/<int:match_id>/settle")
@admin_required
def settle(match_id):
    match = db.get_or_404(Match, match_id)
    if match.is_test:
        raise ValueError("È una partita di prova: non si chiude, eliminala quando hai finito")
    settlement.settle(match, _body().get("overrides") or {}, current_app.config["MATCH_BONUS"])
    db.session.commit()
    push.match_settled(match)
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


@bp.post("/stickers/gift")
@admin_required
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
    """Toglie un account registrato per sbaglio. Chi ha già giocato non si cancella: la classifica resta coerente."""
    user = db.get_or_404(User, user_id)
    if user.id == g.user.id:
        raise ValueError("Non puoi eliminare te stesso")
    if Bet.query.filter_by(user_id=user.id).first() or Multiple.query.filter_by(user_id=user.id).first():
        raise ValueError(f"{user.name} ha già delle giocate: non si può eliminare")
    Prediction.query.filter_by(user_id=user.id).delete()
    PushSubscription.query.filter_by(user_id=user.id).delete()
    Transaction.query.filter_by(user_id=user.id).delete()
    Proposal.query.filter_by(user_id=user.id).delete()
    BetOption.query.filter_by(proposed_by_id=user.id).update({BetOption.proposed_by_id: None})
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

