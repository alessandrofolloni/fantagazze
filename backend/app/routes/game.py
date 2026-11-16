import io
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path

from flask import Blueprint, current_app, g, jsonify, request, send_file
from werkzeug.utils import secure_filename
from sqlalchemy.exc import IntegrityError

from ..auth import _current_user, login_required
from .. import currency, features, ledger, mailer, moderation, proposals, push, report, security, stats, stickers, publicid
from ..models import (Bet, BetOption, Feedback, Match, Multiple, MultipleLeg, Pack, Player, PlayerStat, Prediction,
                      Proposal, PushSubscription, ScoutEvent, Transaction, User, db, iso, utcnow)
from ..settlement import pending_stakes

bp = Blueprint("game", __name__)


@bp.get("/me")
@login_required
def me():
    packs = 0
    if features.on("stickers"):
        stickers.ensure_daily(g.user)
        packs = Pack.query.filter_by(user_id=g.user.id, opened_at=None).count()
    trades = 0
    if features.on("stickers"):
        from ..models import Trade
        trades = Trade.query.filter_by(to_user_id=g.user.id, status="pending").count()
    return jsonify(user={**g.user.to_dict(), "packs": packs, "next_pack_at": stickers.next_daily_at(),
                         "trades": trades})


# ---------- Figurine ----------

@bp.get("/stickers")
@login_required
@features.required("stickers")
def sticker_album():
    stickers.ensure_daily(g.user)
    return jsonify(stickers.collection(g.user))


@bp.get("/users/<handle>/profile")
@login_required
def user_profile(handle):
    """Profilo pubblico di un compagno: punti, obiettivi sbloccati e collezione di figurine (sola lettura).
    Niente email né dati privati."""
    user = db.get_or_404(User, publicid.resolve(handle, [i for (i,) in db.session.query(User.id)]) or 0)
    pending = pending_stakes()
    out = {"user": {"id": publicid.of(user.id), "name": user.name}, "is_me": user.id == g.user.id}
    if features.on("bets"):
        out["points"] = user.balance + (pending.get(user.id) or 0)
        ach = stats.achievements().get(user.id, [])
        out["achievements"] = [{"icon": a["icon"], "name": a["name"], "desc": a["desc"], "tier": a["tier"]}
                               for a in ach if a["unlocked"]]
    if features.on("stickers"):
        album = stickers.collection(user)
        out["album"] = {k: album[k] for k in ("players", "rarities", "owned", "distinct", "total")}
    return jsonify(out)


@bp.get("/stickers/best")
@login_required
@features.required("stickers")
def sticker_best():
    """La carta in mostra nella Home (scelta o, se non c'è, la più preziosa) con il giocatore, se c'è."""
    card = stickers.best_card(g.user)
    player = db.session.get(Player, card["player_id"]) if card and card.get("player_id") else None
    return jsonify(card=card, player=player.to_dict() if player else None)


@bp.get("/stickers/showcase")
@login_required
@features.required("stickers")
def sticker_showcase():
    """Tutte le carte che l'utente può mettere in mostra, dalla più preziosa."""
    cards = stickers.showcase_cards(g.user)
    players = {p.id: p.to_dict() for p in Player.query.filter(Player.id.in_([c["player_id"] for c in cards if c.get("player_id")]))}
    return jsonify(cards=cards, players=players, chosen=g.user.showcase)


@bp.put("/stickers/showcase")
@login_required
@features.required("stickers")
def sticker_showcase_set():
    """Sceglie la carta in mostra ({"key": ...}); senza chiave si torna alla più preziosa."""
    try:
        stickers.set_showcase(g.user, (request.get_json(silent=True) or {}).get("key"))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    db.session.commit()
    return sticker_best()


@bp.get("/stickers/trades")
@login_required
@features.required("stickers")
def sticker_trades():
    try:
        rarity = int(request.args.get("rarity", 0))
    except ValueError:
        rarity = 0
    if request.args.get("kind") == "totw":
        return jsonify(trades=stickers.trades_of(g.user), market=stickers.totw_market(g.user))
    rarity = min(max(rarity, 0), len(stickers.RARITIES) - 1)
    return jsonify(trades=stickers.trades_of(g.user), market=stickers.market(g.user, rarity))


@bp.post("/stickers/wishes")
@login_required
@features.required("stickers")
def sticker_wish():
    """Cuore su una figurina che cerchi (o toglilo): i compagni la vedono negli scambi."""
    data = request.get_json(silent=True) or {}
    if data.get("card_id") is not None:  # carta del Team of the Week
        try:
            card_id = int(data.get("card_id"))
        except (TypeError, ValueError):
            raise ValueError("Carta non valida")
        on = stickers.toggle_card_wish(g.user, card_id)
        db.session.commit()
        return jsonify(on=on, wishes=stickers.wishes_of(g.user.id), card_wishes=stickers.card_wishes_of(g.user.id))
    try:
        on = stickers.toggle_wish(g.user, int(data.get("player_id")), int(data.get("rarity")))
    except (TypeError, ValueError) as e:
        raise ValueError(str(e) if str(e) and "invalid literal" not in str(e) and "int()" not in str(e) else "Figurina non valida")
    db.session.commit()
    return jsonify(on=on, wishes=stickers.wishes_of(g.user.id))


@bp.post("/stickers/trades")
@login_required
@features.required("stickers")
def sticker_trade_propose():
    data = request.get_json(silent=True) or {}
    if data.get("kind") == "totw":
        trade = stickers.propose_totw_trade(g.user, data.get("to_user_id"), data.get("give"), data.get("want"))
        db.session.commit()
        from ..models import ExpansionCard
        who = lambda cid: f"{db.session.get(Player, db.session.get(ExpansionCard, cid).player_id).name} ★{db.session.get(ExpansionCard, cid).nth or 1}"
        push.send([trade.to_user_id], "🤝 Proposta di scambio (Team of the Week)",
                  f"{g.user.name} ti offre {who(trade.give_card_id)} per il tuo {who(trade.want_card_id)}", "/scambi")
        return jsonify(trades=stickers.trades_of(g.user), market=stickers.totw_market(g.user)), 201
    try:
        rarity = int(data.get("rarity"))
    except (TypeError, ValueError):
        raise ValueError("Rarità non valida")
    trade = stickers.propose_trade(g.user, data.get("to_user_id"), rarity, data.get("give"), data.get("want"))
    db.session.commit()
    names = {p.id: p.name for p in Player.query.filter(Player.id.in_([trade.give_player_id, trade.want_player_id]))}
    label = stickers.RARITIES[rarity][1].lower()
    push.send([trade.to_user_id], "🤝 Proposta di scambio",
              f"{g.user.name} ti offre {names.get(trade.give_player_id)} ({label}) per il tuo {names.get(trade.want_player_id)}",
              "/scambi")
    return jsonify(trades=stickers.trades_of(g.user), market=stickers.market(g.user, rarity)), 201


@bp.post("/stickers/trades/<int:trade_id>/<action>")
@login_required
@features.required("stickers")
def sticker_trade_answer(trade_id, action):
    """accept / decline (chi riceve) · cancel (chi propone)."""
    if action not in ("accept", "decline", "cancel"):
        raise ValueError("Azione non valida")
    trade = stickers.answer_trade(g.user, trade_id, {"accept": True, "decline": False, "cancel": None}[action])
    db.session.commit()
    if action == "accept":
        push.send([trade.from_user_id], "🤝 Scambio accettato", f"{g.user.name} ha accettato il tuo scambio", "/scambi")
        for uid in (trade.from_user_id, trade.to_user_id):
            stickers.refresh_bets(uid)  # la figurina nuova può alzare le loro quote
    if trade.kind == "totw":
        return jsonify(trades=stickers.trades_of(g.user), market=stickers.totw_market(g.user), status=trade.status)
    try:
        rarity = int(request.args.get("rarity", trade.rarity))
    except ValueError:
        rarity = trade.rarity
    return jsonify(trades=stickers.trades_of(g.user), market=stickers.market(g.user, rarity), status=trade.status)


@bp.post("/stickers/exchange")
@login_required
@features.required("stickers")
def sticker_exchange():
    """10 doppioni di una rarità → una figurina nuova di quella rarità."""
    try:
        rarity = int((request.get_json(silent=True) or {}).get("rarity"))
    except (TypeError, ValueError):
        raise ValueError("Rarità non valida")
    card = stickers.exchange(g.user, rarity)
    db.session.commit()
    stickers.refresh_bets(g.user.id)
    return jsonify(card=card, album=stickers.collection(g.user))


@bp.post("/stickers/packs/<int:pack_id>/open")
@login_required
@features.required("stickers")
def sticker_open(pack_id):
    pack = db.session.get(Pack, pack_id)
    if not pack or pack.user_id != g.user.id:
        raise ValueError("Bustina inesistente")
    # la bustina si "prenota" con un'unica UPDATE: due richieste insieme non la aprono due volte
    claimed = Pack.query.filter(Pack.id == pack.id, Pack.opened_at.is_(None)).update(
        {Pack.opened_at: utcnow()}, synchronize_session=False)
    if not claimed:
        db.session.rollback()
        raise ValueError("Bustina già aperta")
    db.session.refresh(pack)
    pack.opened_at = None  # la segna aperta open_pack, insieme al contenuto
    cards = stickers.open_pack(pack)
    db.session.commit()
    stickers.refresh_bets(g.user.id)  # una figurina nuova alza le quote delle giocate già fatte (e ti avvisa)
    return jsonify(cards=cards, album=stickers.collection(g.user))


@bp.get("/rules")
def rules():
    # pubblica: la pagina di accesso mostra squadra e campionato
    c = current_app.config
    if not _current_user():  # prima dell'accesso solo quello che serve alle pagine di accesso
        return jsonify(prova=bool(c.get("PROVA")), invite_required=bool(c["INVITE_CODE"]), team_name=c["TEAM_NAME"],
                       league_name=c["LEAGUE_NAME"])
    return jsonify(prova=bool(c.get("PROVA")), invite_required=bool(c["INVITE_CODE"]), team_name=c["TEAM_NAME"],
                   league_name=c["LEAGUE_NAME"], starting_points=c["STARTING_POINTS"],
                   match_bonus=c["MATCH_BONUS"], min_stake=c["MIN_STAKE"],
                   proposals=bool(c["ANTHROPIC_API_KEY"]), published_per_match=c["PUBLISHED_PER_MATCH"],
                   season_end=c["SEASON_END"], prize_first=c["PRIZE_FIRST"], prize_last=c["PRIZE_LAST"],
                   prize_min_bets=c["PRIZE_MIN_BETS"], prize_min_match_share=c["PRIZE_MIN_MATCH_SHARE"],
                   multiple_max_legs=c["MULTIPLE_MAX_LEGS"], multiple_max_odds=c["MULTIPLE_MAX_ODDS"],
                   super_multiple_legs=c["SUPER_MULTIPLE_LEGS"], features=features.get(), currency=currency.get(),
                   feedback=mailer.enabled())


@bp.get("/matches")
@login_required
def matches():
    rows = Match.query.filter((Match.status != "draft") | Match.in_calendar.is_(True))
    if not g.user.is_admin:  # le partite di prova dello scout le vede solo l'admin
        rows = rows.filter(Match.is_test.is_(False))
    rows = rows.order_by(Match.starts_at.desc()).all()
    mine = defaultdict(int)
    for bet in Bet.query.filter_by(user_id=g.user.id):
        mine[bet.option.match_id] += 1
    # una partita ancora in bozza compare nel calendario ma senza scommesse: le quote le pubblica l'admin quando vuole
    return jsonify(matches=[{**m.to_dict(), "my_bets": mine[m.id],
                             "options": len(m.options) if m.status != "draft" else 0} for m in rows])


@bp.get("/matches/<int:match_id>")
@login_required
def match_detail(match_id):
    match = db.get_or_404(Match, match_id)
    if (match.status == "draft" or match.is_test) and not g.user.is_admin:
        return jsonify(error="Partita non ancora pubblicata"), 404
    reveal = not match.accepting_bets  # chi ha giocato cosa si vede solo a scommesse chiuse
    options = []
    levels = stickers.boost_levels(g.user.id) if features.on("stickers") else {}
    # scommesse della partita che l'utente ha già dentro una multipla in corso: da sole non si giocano
    in_multiple = {leg.option_id for leg in MultipleLeg.query.join(Multiple, MultipleLeg.multiple_id == Multiple.id)
                   .filter(Multiple.user_id == g.user.id, Multiple.status == "pending",
                           MultipleLeg.option_id.in_([o.id for o in match.options] or [0]))}
    for option in match.options:
        data = option.to_dict()
        data["in_multiple"] = option.id in in_multiple
        rarity, pct, odds, special = stickers.boost_for(g.user.id, option, levels)
        if rarity is not None:  # la mia figurina del giocatore: quota maggiorata solo per me
            data["boost"] = {"rarity": rarity, "pct": pct, "odds": odds, "special": special}
        mine = next((b for b in option.bets if b.user_id == g.user.id), None)
        data["my_bet"] = {"stake": mine.stake, "odds": mine.odds, "potential_win": mine.potential_win,
                          "status": mine.status, "payout": mine.payout, "boost": mine.boost, "boost_pct": mine.boost_pct} if mine else None
        data["bets_count"] = len(option.bets)
        if reveal:
            data["bettors"] = [{"name": b.user.name, "stake": b.stake} for b in option.bets]
        options.append(data)
    stats, summary, report_url = [], None, None
    # a scommesse chiuse il tabellino si vede anche in diretta, mentre lo scout lo aggiorna
    if match.public_status in ("locked", "settled"):
        stats = [{**s.to_dict(), "name": s.player.name} for s in match.stats if s.played]
        stats.sort(key=lambda s: -s["points"])
        if stats:
            summary = report.summary(match)
        if report.available(match):
            report_url = report.report_path(match)
    mine = Prediction.query.filter_by(match_id=match.id, user_id=g.user.id).first()
    predictions = None
    if reveal:  # i pronostici degli altri si vedono a scommesse chiuse
        predictions = [{"name": p.user.name, "score": f"{p.sets_won}-{p.sets_lost}", "correct": p.correct}
                       for p in Prediction.query.filter_by(match_id=match.id).order_by(Prediction.id)]
    return jsonify(match=match.to_dict(), accepting_bets=match.accepting_bets, options=options, stats=stats,
                   summary=summary, report_url=report_url,
                   prediction={"mine": f"{mine.sets_won}-{mine.sets_lost}" if mine else None,
                               "correct": mine.correct if mine else None,
                               "prize": current_app.config["PREDICTION_PRIZE"], "all": predictions})


@bp.get("/matches/<int:match_id>/report.pdf")
def match_report(match_id):
    """PDF con tutte le statistiche. Si apre senza accesso, ma solo con il link firmato (condivisibile)."""
    match = db.get_or_404(Match, match_id)
    if not report.valid(match.id, request.args.get("k")):
        return jsonify(error="Link non valido"), 404
    if not report.available(match):
        return jsonify(error="Il riepilogo è pronto appena la partita inizia"), 404
    cfg = current_app.config
    logo = Path(cfg["FRONTEND_DIST"]) / "brand" / "logo-tondo.png"
    data = report.pdf(match, cfg["TEAM_NAME"], cfg["LEAGUE_NAME"], str(logo) if logo.is_file() else None)
    name = secure_filename(f"{cfg['TEAM_NAME']}-{match.opponent.name}-{match.starts_at:%Y-%m-%d}.pdf")
    return send_file(io.BytesIO(data), mimetype="application/pdf", download_name=name)


@bp.get("/matches/<int:match_id>/report-avversari.pdf")
def match_report_opponents(match_id):
    """PDF con punti e direzioni d'attacco degli avversari, a parte dal nostro. Stesso link firmato."""
    match = db.get_or_404(Match, match_id)
    if not report.valid(match.id, request.args.get("k")):
        return jsonify(error="Link non valido"), 404
    if not report.available(match):
        return jsonify(error="Il riepilogo è pronto appena la partita inizia"), 404
    cfg = current_app.config
    data = report.pdf_opponents(match, cfg["TEAM_NAME"], cfg["LEAGUE_NAME"])
    name = secure_filename(f"avversari-{match.opponent.name}-{match.starts_at:%Y-%m-%d}.pdf")
    return send_file(io.BytesIO(data), mimetype="application/pdf", download_name=name)


@bp.post("/bets")
@login_required
@features.required("bets")
def place_bet():
    data = request.get_json(silent=True) or {}
    option = db.session.get(BetOption, int(data.get("option_id") or 0))
    try:
        stake = int(data.get("stake"))
    except (TypeError, ValueError):
        return jsonify(error="Puntata non valida"), 400
    if not option or option.match.status == "draft":
        return jsonify(error="Scommessa inesistente"), 404
    if not option.match.accepting_bets:
        return jsonify(error="Le scommesse per questa partita sono chiuse"), 400
    min_stake = current_app.config["MIN_STAKE"]
    if stake < min_stake:
        return jsonify(error=f"La puntata minima è {min_stake} punti"), 400
    in_multiple = (MultipleLeg.query.join(Multiple, MultipleLeg.multiple_id == Multiple.id)
                   .filter(Multiple.user_id == g.user.id, Multiple.status == "pending", MultipleLeg.option_id == option.id).first())
    if in_multiple:
        return jsonify(error="Questa scommessa è già in una tua multipla: non si gioca anche da sola"), 400

    # Scalo il saldo con un'unica UPDATE condizionata: niente saldo negativo con richieste in parallelo.
    updated = User.query.filter(User.id == g.user.id, User.balance >= stake).update(
        {User.balance: User.balance - stake}, synchronize_session=False)
    if not updated:
        db.session.rollback()
        return jsonify(error="Punti insufficienti"), 400
    boost, pct, odds, _ = stickers.boost_for(g.user.id, option)  # figurina del giocatore: quota maggiorata
    bet = Bet(user_id=g.user.id, option_id=option.id, stake=stake, odds=odds, boost=boost, boost_pct=pct if boost is not None else None)
    db.session.add(bet)
    db.session.add(Transaction(user_id=g.user.id, amount=-stake, kind="stake", note=f"Puntata: {option.label}"))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="Hai già scommesso su questa opzione"), 409
    db.session.refresh(g.user)
    return jsonify(bet=bet.to_dict(), balance=g.user.balance), 201


def _own_open_bet(bet_id):
    bet = db.session.get(Bet, bet_id)
    if not bet or bet.user_id != g.user.id:
        raise ValueError("Giocata inesistente")
    if bet.status != "pending" or not bet.option.match.accepting_bets:
        raise ValueError("La partita è iniziata: la giocata non si cambia più")
    return bet


@bp.put("/bets/<int:bet_id>")
@login_required
@features.required("bets")
def change_bet(bet_id):
    """Cambia la puntata finché la partita non inizia. La quota diventa quella attuale della scommessa."""
    bet = _own_open_bet(bet_id)
    try:
        stake = int((request.get_json(silent=True) or {}).get("stake"))
    except (TypeError, ValueError):
        raise ValueError("Puntata non valida")
    min_stake = current_app.config["MIN_STAKE"]
    if stake < min_stake:
        raise ValueError(f"La puntata minima è {min_stake} punti")
    delta = stake - bet.stake
    note = f"Puntata modificata: {bet.option.label}"
    if delta > 0:
        _take_stake(delta, note)
    elif delta < 0:
        ledger.move(g.user, -delta, "refund", note)
    bet.boost, pct, odds, _ = stickers.boost_for(g.user.id, bet.option)
    bet.boost_pct = pct if bet.boost is not None else None
    bet.stake, bet.odds = stake, odds
    db.session.commit()
    db.session.refresh(g.user)
    return jsonify(bet=bet.to_dict(), balance=g.user.balance)


@bp.delete("/bets/<int:bet_id>")
@login_required
@features.required("bets")
def cancel_bet(bet_id):
    """Cancella la giocata finché la partita non inizia: la puntata torna indietro."""
    bet = _own_open_bet(bet_id)
    ledger.move(g.user, bet.stake, "refund", f"Giocata cancellata: {bet.option.label}")
    db.session.delete(bet)
    db.session.commit()
    db.session.refresh(g.user)
    return jsonify(ok=True, balance=g.user.balance)


@bp.delete("/multiples/<int:multiple_id>")
@login_required
@features.required("bets")
def cancel_multiple(multiple_id):
    """Cancella la multipla finché nessuna delle sue partite è iniziata."""
    m = db.session.get(Multiple, multiple_id)
    if not m or m.user_id != g.user.id:
        raise ValueError("Multipla inesistente")
    if m.status != "pending" or not all(leg.option.match.accepting_bets for leg in m.legs):
        raise ValueError("Una delle partite è iniziata: la multipla non si cancella più")
    ledger.move(g.user, m.stake, "refund", f"Multipla cancellata ({len(m.legs)} scommesse)")
    db.session.delete(m)
    db.session.commit()
    db.session.refresh(g.user)
    return jsonify(ok=True, balance=g.user.balance)


def _take_stake(stake, note):
    """Scala la puntata con un'unica UPDATE condizionata: niente saldo negativo con richieste in parallelo."""
    updated = User.query.filter(User.id == g.user.id, User.balance >= stake).update(
        {User.balance: User.balance - stake}, synchronize_session=False)
    if not updated:
        db.session.rollback()
        raise ValueError("Punti insufficienti")
    db.session.add(Transaction(user_id=g.user.id, amount=-stake, kind="stake", note=note))


RESULT_TEMPLATES = {"win", "win_3_0", "win_3_1", "win_3_2", "tie_break", "set_min_1", "win_set_1"}


@bp.post("/multiples")
@login_required
@features.required("bets")
def place_multiple():
    """Multipla: da 2 a MULTIPLE_MAX_LEGS scommesse insieme (dalla quinta è una super multipla), quote
    moltiplicate con un tetto. Vince solo se escono tutte."""
    cfg = current_app.config
    data = request.get_json(silent=True) or {}
    try:
        stake = int(data.get("stake"))
        ids = [int(x) for x in data.get("option_ids") or []]
    except (TypeError, ValueError):
        raise ValueError("Multipla non valida")
    if not 2 <= len(ids) <= cfg["MULTIPLE_MAX_LEGS"] or len(set(ids)) != len(ids):
        raise ValueError(f"Una multipla ha da 2 a {cfg['MULTIPLE_MAX_LEGS']} scommesse diverse")
    if stake < cfg["MIN_STAKE"]:
        raise ValueError(f"La puntata minima è {cfg['MIN_STAKE']} punti")
    options = [db.session.get(BetOption, i) for i in ids]
    if any(o is None or o.match.status == "draft" for o in options):
        raise ValueError("Scommessa inesistente")
    if any(not o.match.accepting_bets for o in options):
        raise ValueError("Una delle partite è già chiusa alle scommesse")
    # niente combinazioni scontate: un solo risultato per partita, un solo tipo di scommessa per giocatore
    results = [o.match_id for o in options if o.template in RESULT_TEMPLATES]
    if len(results) != len(set(results)):
        raise ValueError("Nella stessa multipla va al massimo una scommessa sul risultato per partita")
    pairs = [(o.template, o.player_id) for o in options if o.player_id]
    if len(pairs) != len(set(pairs)):
        raise ValueError("Due scommesse dello stesso tipo sullo stesso giocatore non vanno insieme")
    # una quota già giocata da sola non va anche in multipla (si prenderebbe due volte lo stesso risultato)
    already = Bet.query.filter(Bet.user_id == g.user.id, Bet.option_id.in_(ids), Bet.status == "pending").first()
    if already:
        raise ValueError(f"«{already.option.label}» l'hai già giocata da sola: non può stare anche in una multipla")
    levels = stickers.boost_levels(g.user.id)
    leg_odds = [stickers.boost_for(g.user.id, o, levels)[2] for o in options]  # con il bonus delle tue figurine
    odds = 1.0
    for v in leg_odds:
        odds *= v
    odds = round(min(odds, cfg["MULTIPLE_MAX_ODDS"]), 2)
    _take_stake(stake, f"Multipla da {len(options)} scommesse")
    multiple = Multiple(user_id=g.user.id, stake=stake, odds=odds,
                        legs=[MultipleLeg(option_id=o.id, odds=v) for o, v in zip(options, leg_odds)])
    db.session.add(multiple)
    db.session.commit()
    db.session.refresh(g.user)
    return jsonify(multiple=multiple.to_dict(), balance=g.user.balance), 201


@bp.put("/matches/<int:match_id>/prediction")
@login_required
@features.required("bets")
def predict(match_id):
    """Pronostico del risultato esatto: si può cambiare fino all'inizio della partita."""
    match = db.get_or_404(Match, match_id)
    if match.status == "draft" or not match.accepting_bets:
        raise ValueError("I pronostici si chiudono all'inizio della partita")
    data = request.get_json(silent=True) or {}
    try:
        won, lost = int(data.get("sets_won")), int(data.get("sets_lost"))
    except (TypeError, ValueError):
        raise ValueError("Pronostico non valido")
    if not ((won == 3 and 0 <= lost <= 2) or (lost == 3 and 0 <= won <= 2)):
        raise ValueError("Il risultato finale ha una squadra a 3 set")
    p = Prediction.query.filter_by(match_id=match.id, user_id=g.user.id).first()
    if not p:
        p = Prediction(match_id=match.id, user_id=g.user.id, sets_won=won, sets_lost=lost)
        db.session.add(p)
    p.sets_won, p.sets_lost = won, lost
    db.session.commit()
    return jsonify(prediction=f"{won}-{lost}")


@bp.get("/bets/mine")
@login_required
def my_bets():
    bets = Bet.query.filter_by(user_id=g.user.id).order_by(Bet.created_at.desc()).all()
    multiples = Multiple.query.filter_by(user_id=g.user.id).order_by(Multiple.created_at.desc()).all()
    return jsonify(bets=[b.to_dict() for b in bets], multiples=[m.to_dict() for m in multiples])


@bp.get("/transactions")
@login_required
def transactions():
    rows = Transaction.query.filter_by(user_id=g.user.id).order_by(Transaction.id.desc()).limit(200)
    return jsonify(transactions=[t.to_dict() for t in rows])


@bp.get("/leaderboard")
@login_required
def leaderboard():
    pending = pending_stakes()
    counts = defaultdict(lambda: {"won": 0, "lost": 0})
    for user_id, status, count in (
        db.session.query(Bet.user_id, Bet.status, db.func.count()).group_by(Bet.user_id, Bet.status)
    ):
        if status in ("won", "lost"):
            counts[user_id][status] = count
    rows = []
    for user in User.query.all():
        in_play = pending.get(user.id, 0) or 0
        rows.append({"id": user.id, "name": user.name, "balance": user.balance, "in_play": in_play,
                     # il saldo conta anche i punti già puntati e non ancora decisi
                     "total": user.balance + in_play, **counts[user.id]})
    rows.sort(key=lambda r: (-r["total"], r["name"].lower()))
    for i, row in enumerate(rows):
        row["rank"] = i + 1 if i == 0 or row["total"] != rows[i - 1]["total"] else rows[i - 1]["rank"]
    # requisiti per il primo premio: chi non li ha resta in classifica ma non vince la cena
    prize = stats.prize_eligibility()
    for row in rows:
        row.update(prize_bets=prize["users"][row["id"]]["bets"], prize_matches=prize["users"][row["id"]]["matches"],
                   eligible=prize["users"][row["id"]]["eligible"])
    for row in rows:
        row["id"] = publicid.of(row["id"])  # il numero vero del database non esce
    return jsonify(leaderboard=rows, prize={k: prize[k] for k in ("min_bets", "min_matches", "settled_matches")})


# ---------- Notifiche ----------

@bp.get("/push/key")
@login_required
def push_key():
    key = current_app.config["VAPID_PUBLIC_KEY"]
    return jsonify(key=key or None, subscribed=bool(PushSubscription.query.filter_by(user_id=g.user.id).count()))


@bp.post("/push/subscribe")
@login_required
def push_subscribe():
    data = request.get_json(silent=True) or {}
    endpoint, keys = data.get("endpoint"), data.get("keys") or {}
    if not (isinstance(endpoint, str) and endpoint.startswith("https://") and keys.get("p256dh") and keys.get("auth")):
        raise ValueError("Iscrizione alle notifiche non valida")
    sub = PushSubscription.query.filter_by(endpoint=endpoint).first() or PushSubscription(endpoint=endpoint)
    sub.user_id, sub.p256dh, sub.auth = g.user.id, keys["p256dh"], keys["auth"]
    db.session.add(sub)
    db.session.commit()
    return jsonify(ok=True), 201


@bp.post("/push/unsubscribe")
@login_required
def push_unsubscribe():
    endpoint = (request.get_json(silent=True) or {}).get("endpoint")
    PushSubscription.query.filter_by(user_id=g.user.id, endpoint=endpoint).delete()
    db.session.commit()
    return jsonify(ok=True)


@bp.post("/push/test")
@login_required
def push_test():
    sent = push.send([g.user.id], "🏐 FantaGazze", "Le notifiche funzionano!", "/")
    return jsonify(sent=sent)


@bp.get("/leaderboard/history")
@login_required
def leaderboard_history():
    data = stats.history()
    for u in data["users"]:
        u["id"] = publicid.of(u["id"])
    return jsonify(data)


@bp.get("/records")
@login_required
def records():
    """Record della lega e, per la classifica, gli obiettivi sbloccati da ognuno (dal più raro)."""
    ach = stats.achievements()
    rarity = Counter(a["key"] for items in ach.values() for a in items if a["unlocked"])
    badges = {publicid.of(uid): sorted([{"icon": a["icon"], "name": a["name"], "detail": a["desc"]} for a in items
                                if a["unlocked"]], key=lambda b: rarity[_key_of(b["name"])])
              for uid, items in ach.items()}
    return jsonify(records=stats.records(), badges=badges)


def _key_of(name):
    return next(key for key, _, n, *_ in stats.ACHIEVEMENTS if n == name)


@bp.get("/achievements")
@login_required
def achievements():
    """I 20 obiettivi dell'utente con il progresso, e quanti li hanno sbloccati."""
    ach = stats.achievements()
    rarity = Counter(a["key"] for items in ach.values() for a in items if a["unlocked"])
    mine = ach.get(g.user.id, [])
    return jsonify(achievements=[{**a, "unlocked_by": rarity[a["key"]]} for a in mine], players=len(ach),
                   unlocked=sum(1 for a in mine if a["unlocked"]))


@bp.get("/matches/<int:match_id>/recap")
@login_required
def match_recap(match_id):
    match = db.get_or_404(Match, match_id)
    if match.status != "settled":
        return jsonify(error="La giornata non è ancora chiusa"), 404
    return jsonify(stats.recap(match, g.user))


@bp.get("/team/rankings")
@login_required
def team_rankings():
    return jsonify(rankings=stats.team_rankings())


@bp.get("/players")
@login_required
def players():
    totals = defaultdict(lambda: {"matches": 0, "points": 0, "aces": 0, "blocks": 0})
    rows = (db.session.query(PlayerStat).join(Match, PlayerStat.match_id == Match.id)
            .filter(Match.status == "settled", PlayerStat.played.is_(True)))
    for s in rows:
        t = totals[s.player_id]
        t["matches"] += 1
        t["points"] += s.points
        t["aces"] += s.aces
        t["blocks"] += s.blocks
    # ai compagni nome, numero, ruolo e statistiche vere: i titolari presunti li vede solo l'admin
    roster = Player.query.filter(Player.active.is_(True), Player.role != "A").order_by(Player.number, Player.name)
    return jsonify(players=[{"id": p.id, "name": p.name, "number": p.number, "role": p.role, "season": totals[p.id],
                             "absent": bool(p.absent)} for p in roster])



@bp.get("/players/<int:player_id>")
@login_required
def player_detail(player_id):
    """Scheda di un giocatore: partita per partita e riepilogo stagione (medie, percentuali).
    Contano le partite già iniziate in cui è entrato; quelle ancora in corso sono segnate."""
    player = db.get_or_404(Player, player_id)
    if player.role == "A":
        return jsonify(error="Giocatore inesistente"), 404
    rows = (db.session.query(PlayerStat, Match).join(Match, PlayerStat.match_id == Match.id)
            .filter(PlayerStat.player_id == player.id, PlayerStat.played.is_(True),
                    Match.status.in_(("open", "locked", "settled")), Match.is_test.is_(False))
            .order_by(Match.starts_at).all())
    # partite in cui lo scout ha segnato le formazioni: solo lì si sa chi è partito titolare
    # (il referto a mano ha i set giocati, ma non chi è partito in campo)
    with_lineups = {mid for (mid,) in db.session.query(ScoutEvent.match_id).filter(
        ScoutEvent.kind == "lineup", ScoutEvent.match_id.in_([m.id for _, m in rows])).distinct()}
    matches = []
    for s, m in rows:
        if m.public_status not in ("locked", "settled"):
            continue
        team_points = sum(a for a, _ in m.set_scores) if m.set_scores else None
        sets = (m.sets_won or 0) + (m.sets_lost or 0)
        matches.append({
            "match_id": m.id, "date": iso(m.starts_at), "opponent": m.opponent.name, "home": m.home,
            "result": f"{m.sets_won}-{m.sets_lost}" if m.sets_won is not None else None,
            "won": m.sets_won == 3, "live": m.status != "settled" and not (m.sets_won == 3 or m.sets_lost == 3),
            "team_sets": sets, "team_points": team_points,
            "sets_played": s.sets_played or None, "sets_started": s.sets_started or None,
            "lineups": m.id in with_lineups,
            "points": s.points, "attack": max(0, s.points - s.aces - s.blocks), "aces": s.aces, "blocks": s.blocks,
            "serve_errors": s.serve_errors, "attack_errors": s.attack_errors or 0, "other_errors": s.other_errors or 0,
            "yellow_card": s.yellow_card, "red_card": s.red_card,
        })
    return jsonify(player={"id": player.id, "name": player.name, "number": player.number, "role": player.role},
                   matches=matches[::-1], summary=_player_summary(matches))


def _player_summary(matches):
    """Totali, medie e percentuali sulle partite giocate."""
    if not matches:
        return None
    keys = ("points", "attack", "aces", "blocks", "serve_errors", "attack_errors", "other_errors")
    tot = {k: sum(m[k] for m in matches) for k in keys}
    n = len(matches)
    # set giocati: dallo scout se c'è, altrimenti tutti i set della partita
    sets = sum(m["sets_played"] or m["team_sets"] for m in matches) or None
    tracked = [m for m in matches if m["sets_played"] and m["lineups"]]
    errors = tot["serve_errors"] + tot["attack_errors"] + tot["other_errors"]
    with_team = [m for m in matches if m["team_points"]]
    pct = lambda a, b: round(100 * a / b) if b else None
    per = lambda a, b: round(a / b, 2) if b else None
    best = max(matches, key=lambda m: m["points"])
    return {
        "matches": n, "sets": sets, "wins": sum(1 for m in matches if m["won"]), "totals": tot, "errors": errors,
        "per_match": {k: per(tot[k], n) for k in keys},
        "per_set": {k: per(tot[k], sets) for k in keys},
        "errors_per_set": per(errors, sets),
        "points_mix": {"attack": pct(tot["attack"], tot["points"]), "aces": pct(tot["aces"], tot["points"]),
                       "blocks": pct(tot["blocks"], tot["points"])},
        "team_share": pct(sum(m["points"] for m in with_team), sum(m["team_points"] for m in with_team)),
        "starter_share": pct(sum(m["sets_started"] or 0 for m in tracked), sum(m["sets_played"] for m in tracked)),
        "points_per_error": per(tot["points"], errors),
        "net_per_match": per(tot["points"] - errors, n),  # punti fatti meno errori: il "saldo" medio
        "best": {"points": best["points"], "opponent": best["opponent"], "date": best["date"]},
        "cards": sum(1 for m in matches if m["yellow_card"] or m["red_card"]),
    }


# ---------- Giocate proposte dagli utenti ----------

def _open_for_proposals(match):
    if not current_app.config["ANTHROPIC_API_KEY"]:
        raise ValueError("Le proposte non sono attive")
    if match.status == "draft" or not match.accepting_bets:
        raise ValueError("Le proposte si fanno solo finché le scommesse sono aperte")


@bp.post("/matches/<int:match_id>/proposals")
@login_required
@features.required("bets")
def propose(match_id):
    """L'AI valuta la giocata e la riscrive: l'utente la vede e decide se pubblicarla."""
    match = db.get_or_404(Match, match_id)
    _open_for_proposals(match)
    text = " ".join(((request.get_json(silent=True) or {}).get("text") or "").split())
    if not 5 <= len(text) <= 300:
        raise ValueError("Scrivi la giocata in poche parole (al massimo 300 caratteri)")
    moderation.check_text(text, "La giocata")
    used = Proposal.query.filter_by(match_id=match.id, user_id=g.user.id).count()
    limit = current_app.config["PROPOSALS_PER_MATCH"]
    if used >= limit:
        raise ValueError(f"Hai già fatto {limit} proposte per questa partita")
    try:
        result = proposals.evaluate(match, text)
    except Exception:  # AI non raggiungibile o risposta strana: non deve rompere la pagina
        current_app.logger.exception("Valutazione proposta fallita")
        return jsonify(error="L'AI non risponde in questo momento, riprova tra poco"), 503
    proposal = Proposal(match_id=match.id, user_id=g.user.id, text=text, **{k: v for k, v in result.items()})
    db.session.add(proposal)
    db.session.commit()
    return jsonify(proposal=proposal.to_dict()), 201


@bp.post("/proposals/<int:proposal_id>/publish")
@login_required
@features.required("bets")
def publish_proposal(proposal_id):
    """Pubblica la proposta per tutti: diventa una scommessa della partita, con la quota proposta dall'AI."""
    proposal = db.get_or_404(Proposal, proposal_id)
    if proposal.user_id != g.user.id:
        return jsonify(error="Non è una tua proposta"), 403
    match = db.session.get(Match, proposal.match_id)
    _open_for_proposals(match)
    if not proposal.accepted:
        raise ValueError("Questa proposta non è stata accettata")
    if proposal.option_id:
        raise ValueError("L'hai già pubblicata")
    if proposal.label.lower() in {o.label.lower() for o in match.options}:
        raise ValueError("C'è già una scommessa uguale")
    published = BetOption.query.filter_by(match_id=match.id, proposed_by_id=g.user.id).count()
    limit = current_app.config["PUBLISHED_PER_MATCH"]
    if published >= limit:
        raise ValueError(f"Puoi pubblicare al massimo {limit} giocate per partita")
    option = BetOption(match_id=match.id, template=proposal.template, player_id=proposal.player_id,
                       threshold=proposal.threshold, label=proposal.label, probability=proposal.probability,
                       odds=proposal.odds, proposed_by_id=g.user.id)
    db.session.add(option)
    db.session.flush()
    proposal.option_id = option.id
    db.session.commit()
    return jsonify(proposal=proposal.to_dict(), option=option.to_dict()), 201


# ---------- Segreti ----------

@bp.post("/eggs")
@login_required
def easter_egg():
    """Un segreto trovato nell'app: sblocca gli obiettivi rari Curioso e Detective."""
    from .. import eggs
    new = eggs.find(g.user, (request.get_json(silent=True) or {}).get("key"))
    from ..models import EasterEgg
    return jsonify(new=new, found=EasterEgg.query.filter_by(user_id=g.user.id).count(), total=len(eggs.EGGS))


# ---------- Segnalazioni ----------

FEEDBACK_KINDS = {"bug": "Problema", "idea": "Idea"}


@bp.post("/feedback")
@login_required
def feedback():
    """Segnala un problema o proponi un'idea: la mail arriva a chi gestisce l'app, con l'indirizzo per rispondere."""
    data = request.get_json(silent=True) or {}
    kind = data.get("kind") if data.get("kind") in FEEDBACK_KINDS else "bug"
    text = (data.get("text") or "").strip()
    page = (data.get("page") or "")[:200]
    if not 10 <= len(text) <= 2000:
        raise ValueError("Scrivi qualche parola in più (da 10 a 2000 caratteri)")
    if security.too_many("feedback", str(g.user.id)):
        return security.blocked_response()
    if not mailer.enabled():
        return jsonify(error="Le segnalazioni non sono ancora attive: avvisa l'admin a voce"), 503
    since = utcnow() - timedelta(days=1)
    limit = current_app.config["FEEDBACK_PER_DAY"]
    if Feedback.query.filter(Feedback.user_id == g.user.id, Feedback.created_at >= since).count() >= limit:
        raise ValueError(f"Hai già mandato {limit} segnalazioni oggi: riprova domani")
    row = Feedback(user_id=g.user.id, kind=kind, text=text, page=page)
    db.session.add(row)
    db.session.commit()
    cfg = current_app.config
    body = (f"{FEEDBACK_KINDS[kind]} da {g.user.name} ({g.user.email})\n"
            f"Squadra: {cfg['TEAM_NAME']}\nPagina: {page or '-'}\n\n{text}\n")
    row.emailed = mailer.send(cfg["REPORT_EMAIL"], f"[{cfg['TEAM_NAME']}] {FEEDBACK_KINDS[kind]}: {' '.join(text[:60].split())}", body,
                              reply_to=g.user.email)
    db.session.commit()
    if not row.emailed:
        return jsonify(error="Non sono riuscito a mandare la segnalazione, riprova più tardi"), 503
    return jsonify(ok=True), 201

