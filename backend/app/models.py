import json
from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

from . import publicid
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()

ROLES = {
    "P": "Palleggiatore",
    "O": "Opposto",
    "S": "Schiacciatore",
    "C": "Centrale",
    "L": "Libero",
    "A": "Allenatore",
}
FIELD_ROLES = "POSC"  # chi può stare nei 6 in campo (il libero va a parte, l'allenatore non gioca)
USAGES = {"titolare": "Titolare", "rotazione": "Rotazione", "panchina": "Panchina"}
MATCH_STATUSES = ("draft", "open", "locked", "settled", "cancelled")
OUTCOMES = ("pending", "won", "lost", "void")


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso(dt):
    return dt.replace(tzinfo=timezone.utc).isoformat() if dt else None


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    name = db.Column(db.String(80), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    is_scorer = db.Column(db.Boolean, default=False, nullable=False)  # può inserire lo scout
    # la scheda del giocatore della rosa che è questa persona (la sceglie l'admin): serve a «Le mie statistiche»
    player_id = db.Column(db.Integer, db.ForeignKey("player.id"))
    balance = db.Column(db.Integer, default=0, nullable=False)
    showcase = db.Column(db.String(40))  # carta scelta per la vetrina della Home (vedi stickers.showcase_cards)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    # cambia a ogni nuova password: gli accessi fatti prima smettono di valere (vedi auth.make_token)
    token_version = db.Column(db.Integer, default=0, nullable=False)
    # informativa privacy accettata alla registrazione (e quale versione)
    privacy_accepted_at = db.Column(db.DateTime)
    privacy_version = db.Column(db.String(10))

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "id": self.id,
            "handle": publicid.of(self.id),
            "email": self.email,
            "name": self.name,
            "is_admin": self.is_admin,
            "is_scorer": self.is_scorer,
            "can_scout": self.is_admin or self.is_scorer,
            "player_id": self.player_id,
            "is_superadmin": self.is_superadmin,
            "balance": self.balance,
        }

    @property
    def is_superadmin(self):
        """Il proprietario dell'app: admin con l'email in ADMIN_EMAILS. Solo lui regala bustine extra."""
        from flask import current_app
        return bool(self.is_admin and (self.email or "").lower() in current_app.config["ADMIN_EMAILS"])


class Player(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    number = db.Column(db.Integer)
    role = db.Column(db.String(1), nullable=False)
    skill = db.Column(db.Integer, default=3, nullable=False)  # 1-5
    usage = db.Column(db.String(12), default="rotazione", nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)
    # assente per un periodo (infortunio, lavoro…): resta in rosa e nelle figurine, ma niente scommesse né scout
    absent = db.Column(db.Boolean, default=False, nullable=False)
    # figurine: foto caricata dall'admin e avatar disegnato da lei (file in instance/uploads)
    photo = db.Column(db.String(120))
    avatar = db.Column(db.String(120))

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "number": self.number,
            "role": self.role,
            "role_label": ROLES.get(self.role, self.role),
            "skill": self.skill,
            "usage": self.usage,
            "starter": self.usage == "titolare",
            "active": self.active,
            "absent": bool(self.absent),
            "avatar_url": f"/media/{self.avatar}" if self.avatar else None,
        }


class Opponent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    strength = db.Column(db.Integer, default=3, nullable=False)  # 1-5

    def to_dict(self):
        return {"id": self.id, "name": self.name, "strength": self.strength}


class Match(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    opponent_id = db.Column(db.Integer, db.ForeignKey("opponent.id"), nullable=False)
    starts_at = db.Column(db.DateTime, nullable=False)  # UTC
    home = db.Column(db.Boolean, default=True, nullable=False)
    status = db.Column(db.String(10), default="draft", nullable=False)
    sets_won = db.Column(db.Integer)
    sets_lost = db.Column(db.Integer)
    # punti di ogni set, es. [[25, 20], [23, 25], [12, 9]]: l'ultimo può essere in corso
    set_scores_json = db.Column(db.Text)
    # nostri cambi e timeout in tutta la partita (dallo scout o dal referto); None = non registrati
    subs = db.Column(db.Integer)
    timeouts = db.Column(db.Integer)
    settled_at = db.Column(db.DateTime)
    reminded_at = db.Column(db.DateTime)  # promemoria "chiude tra poco" già mandato
    # partita finta per provare lo scout: la vedono solo admin e scout, non si chiude e non entra nelle statistiche
    is_test = db.Column(db.Boolean, default=False, nullable=False)
    # calendario: dove si gioca, e se la partita si vede già a tutti anche senza scommesse (quote su richiesta)
    venue = db.Column(db.String(120))  # palestra
    address = db.Column(db.String(200))
    in_calendar = db.Column(db.Boolean, default=False, nullable=False)

    opponent = db.relationship("Opponent")
    options = db.relationship(
        "BetOption", back_populates="match", cascade="all, delete-orphan", order_by="BetOption.id"
    )
    stats = db.relationship("PlayerStat", back_populates="match", cascade="all, delete-orphan")

    @property
    def set_scores(self):
        return json.loads(self.set_scores_json) if self.set_scores_json else []

    @set_scores.setter
    def set_scores(self, value):
        self.set_scores_json = json.dumps(value) if value else None

    @property
    def accepting_bets(self):
        return self.status == "open" and utcnow() < self.starts_at

    @property
    def public_status(self):
        # Una partita "open" già iniziata è di fatto chiusa alle scommesse.
        if self.status == "open" and not self.accepting_bets:
            return "locked"
        return self.status

    def to_dict(self):
        return {
            "id": self.id,
            "opponent": self.opponent.to_dict(),
            "starts_at": iso(self.starts_at),
            "home": self.home,
            "status": self.public_status,
            "admin_status": self.status,
            "sets_won": self.sets_won,
            "sets_lost": self.sets_lost,
            "set_scores": self.set_scores,
            "subs": self.subs,
            "timeouts": self.timeouts,
            "is_test": self.is_test,
            "venue": self.venue,
            "address": self.address,
            "in_calendar": self.in_calendar,
        }


class PlayerStat(db.Model):
    __table_args__ = (db.UniqueConstraint("match_id", "player_id"),)

    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(db.Integer, db.ForeignKey("match.id"), nullable=False)
    player_id = db.Column(db.Integer, db.ForeignKey("player.id"), nullable=False)
    played = db.Column(db.Boolean, default=False, nullable=False)
    points = db.Column(db.Integer, default=0, nullable=False)
    aces = db.Column(db.Integer, default=0, nullable=False)
    blocks = db.Column(db.Integer, default=0, nullable=False)
    serve_errors = db.Column(db.Integer, default=0, nullable=False)
    yellow_card = db.Column(db.Boolean, default=False, nullable=False)
    red_card = db.Column(db.Boolean, default=False, nullable=False)  # rosso, espulsione o squalifica
    attack_errors = db.Column(db.Integer, default=0, nullable=False)  # solo dallo scout
    other_errors = db.Column(db.Integer, default=0, nullable=False)
    # solo dallo scout, per l'efficienza: murate prese, attacchi e battute rimasti in gioco
    blocked = db.Column(db.Integer, default=0, nullable=False)
    attacks_in_play = db.Column(db.Integer, default=0, nullable=False)
    serves_in_play = db.Column(db.Integer, default=0, nullable=False)
    # dallo scout con formazioni: set in cui è stato in campo e set in cui è partito titolare
    # conteggi in più dallo scout (ricezione, difesa, qualità): {"rec_pp": 3, "def_m": 1, ...}
    extra_json = db.Column(db.Text)
    sets_played = db.Column(db.Integer, default=0, nullable=False)
    sets_started = db.Column(db.Integer, default=0, nullable=False)

    match = db.relationship("Match", back_populates="stats")
    player = db.relationship("Player")

    def to_dict(self):
        return {
            "player_id": self.player_id,
            "played": self.played,
            "points": self.points,
            "attack": max(0, self.points - self.aces - self.blocks),  # attacchi punto
            "aces": self.aces,
            "blocks": self.blocks,
            "serve_errors": self.serve_errors,
            "yellow_card": self.yellow_card,
            "red_card": self.red_card,
            "attack_errors": self.attack_errors or 0,
            "other_errors": self.other_errors or 0,
            "blocked": self.blocked or 0,
            "attacks_in_play": self.attacks_in_play or 0,
            "serves_in_play": self.serves_in_play or 0,
            "extra": json.loads(self.extra_json) if self.extra_json else {},
            "sets_played": self.sets_played,
            "sets_started": self.sets_started,
        }


class ScoutEvent(db.Model):
    """Un'azione registrata dallo scout. Punteggio, set e statistiche si ricalcolano da qui."""
    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(db.Integer, db.ForeignKey("match.id"), nullable=False, index=True)
    set_no = db.Column(db.Integer, nullable=False)
    # lineup | sub | timeout | point_us | point_them | card
    kind = db.Column(db.String(12), nullable=False)
    detail = db.Column(db.String(16))
    player_id = db.Column(db.Integer, db.ForeignKey("player.id"))
    player_out_id = db.Column(db.Integer, db.ForeignKey("player.id"))
    players_json = db.Column(db.Text)  # formazione: {"court": [...], "libero": [...]}
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    # campetto (se l'admin lo attiva): zona di partenza e di arrivo dell'attacco, numero dell'avversario
    from_zone = db.Column(db.Integer)
    to_zone = db.Column(db.Integer)
    # freccia libera (trascinata sul campetto): punti da 0 a 1 sul campo intero, chi attacca o batte sta sotto
    # (x da sinistra a destra, y dalla linea di fondo in alto a quella in basso; la rete è a 0,5)
    quality = db.Column(db.String(4))  # qualità dell'azione: "++", "+", "-" (e "cov" per l'attacco coperto)
    fx = db.Column(db.Float)
    fy = db.Column(db.Float)
    tx = db.Column(db.Float)
    ty = db.Column(db.Float)
    opp_number = db.Column(db.Integer)
    client_id = db.Column(db.String(40), index=True)  # id dato dal telefono: se arriva due volte (rete a singhiozzo) conta una sola volta

    user = db.relationship("User")

    @property
    def players(self):
        return json.loads(self.players_json) if self.players_json else {}


class BetOption(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(db.Integer, db.ForeignKey("match.id"), nullable=False)
    template = db.Column(db.String(40), nullable=False)
    player_id = db.Column(db.Integer, db.ForeignKey("player.id"))
    threshold = db.Column(db.Integer)
    label = db.Column(db.String(200), nullable=False)
    probability = db.Column(db.Float)
    odds = db.Column(db.Float, nullable=False)
    outcome = db.Column(db.String(8), default="pending", nullable=False)
    proposed_by_id = db.Column(db.Integer, db.ForeignKey("user.id"))  # scommessa proposta da un utente
    note = db.Column(db.String(200))  # perché l'AI ha dato questa probabilità (solo per l'admin)
    raw_probability = db.Column(db.Float)  # stima del calcolo prima della correzione dagli esiti

    match = db.relationship("Match", back_populates="options")
    player = db.relationship("Player")
    bets = db.relationship("Bet", back_populates="option")
    proposed_by = db.relationship("User")

    def to_dict(self, admin=False):
        data = {
            "id": self.id,
            "match_id": self.match_id,
            "template": self.template,
            "player_id": self.player_id,
            "label": self.label,
            "odds": self.odds,
            "outcome": self.outcome,
            "proposed_by": self.proposed_by.name if self.proposed_by else None,
        }
        if admin:
            data["probability"] = self.probability
            data["threshold"] = self.threshold
            data["note"] = self.note
        return data


BOOST_PCT_OLD = [5, 10, 15, 25]  # per le giocate fatte prima che si salvasse la percentuale


class Bet(db.Model):
    __table_args__ = (db.UniqueConstraint("user_id", "option_id"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    option_id = db.Column(db.Integer, db.ForeignKey("bet_option.id"), nullable=False)
    stake = db.Column(db.Integer, nullable=False)
    odds = db.Column(db.Float, nullable=False)  # quota al momento della giocata (con l'eventuale bonus figurina)
    boost = db.Column(db.Integer)  # rarità della figurina che ha maggiorato la quota (0 bronzo … 3 platino)
    boost_pct = db.Column(db.Integer)  # percentuale di bonus applicata (con una carta speciale sono 5 punti in più)
    status = db.Column(db.String(8), default="pending", nullable=False)
    payout = db.Column(db.Integer, default=0, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User")
    option = db.relationship("BetOption", back_populates="bets")

    @property
    def potential_win(self):
        return round(self.stake * self.odds)

    def to_dict(self):
        return {
            "id": self.id,
            "option": self.option.to_dict(),
            "match": self.option.match.to_dict(),
            "stake": self.stake,
            "odds": self.odds,
            "boost": self.boost, "boost_pct": self.boost_pct if self.boost_pct is not None else (BOOST_PCT_OLD[self.boost] if self.boost is not None else None),
            "potential_win": self.potential_win,
            "status": self.status,
            "payout": self.payout,
            "created_at": iso(self.created_at),
            # si cambia o si cancella finché la partita non inizia
            "editable": self.status == "pending" and self.option.match.accepting_bets,
        }


class Proposal(db.Model):
    """Una giocata proposta da un utente e riscritta dall'AI. Diventa una BetOption solo se l'utente la pubblica."""
    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(db.Integer, db.ForeignKey("match.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    text = db.Column(db.String(300), nullable=False)  # quello che ha scritto l'utente
    accepted = db.Column(db.Boolean, default=False, nullable=False)
    reason = db.Column(db.String(300), default="", nullable=False)
    label = db.Column(db.String(200))
    template = db.Column(db.String(40))
    player_id = db.Column(db.Integer, db.ForeignKey("player.id"))
    threshold = db.Column(db.Integer)
    probability = db.Column(db.Float)
    odds = db.Column(db.Float)
    option_id = db.Column(db.Integer, db.ForeignKey("bet_option.id"))  # valorizzato quando viene pubblicata
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "text": self.text,
            "accepted": self.accepted,
            "reason": self.reason,
            "label": self.label,
            "odds": self.odds,
            "automatic": self.template != "custom",  # esito calcolato dal referto, non deciso dall'admin
            "published": self.option_id is not None,
        }


class Multiple(db.Model):
    """Giocata multipla: più scommesse insieme, quote moltiplicate. Vince solo se escono tutte."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    stake = db.Column(db.Integer, nullable=False)
    odds = db.Column(db.Float, nullable=False)  # prodotto delle quote al momento della giocata
    status = db.Column(db.String(8), default="pending", nullable=False)  # pending, won, lost, void
    payout = db.Column(db.Integer, default=0, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User")
    legs = db.relationship("MultipleLeg", back_populates="multiple", cascade="all, delete-orphan",
                           order_by="MultipleLeg.id")

    @property
    def potential_win(self):
        return round(self.stake * self.odds)

    def to_dict(self):
        return {
            "id": self.id, "stake": self.stake, "odds": self.odds, "status": self.status, "payout": self.payout,
            "potential_win": self.potential_win, "created_at": iso(self.created_at),
            "legs": [leg.to_dict() for leg in self.legs],
            "editable": self.status == "pending" and all(leg.option.match.accepting_bets for leg in self.legs),
        }


class MultipleLeg(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    multiple_id = db.Column(db.Integer, db.ForeignKey("multiple.id"), nullable=False, index=True)
    option_id = db.Column(db.Integer, db.ForeignKey("bet_option.id"), nullable=False, index=True)
    odds = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(8), default="pending", nullable=False)

    multiple = db.relationship("Multiple", back_populates="legs")
    option = db.relationship("BetOption")

    def to_dict(self):
        m = self.option.match
        return {"option_id": self.option_id, "label": self.option.label, "odds": self.odds, "status": self.status,
                "match": {"id": m.id, "opponent": m.opponent.name, "home": m.home, "starts_at": iso(m.starts_at)}}


class Prediction(db.Model):
    """Pronostico del risultato esatto in set: chi indovina prende un premio fisso."""
    __table_args__ = (db.UniqueConstraint("user_id", "match_id"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    match_id = db.Column(db.Integer, db.ForeignKey("match.id"), nullable=False, index=True)
    sets_won = db.Column(db.Integer, nullable=False)
    sets_lost = db.Column(db.Integer, nullable=False)
    correct = db.Column(db.Boolean)  # deciso alla chiusura della giornata
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User")


class PushSubscription(db.Model):
    """Un telefono o browser che ha accettato le notifiche."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    endpoint = db.Column(db.String(600), unique=True, nullable=False)
    p256dh = db.Column(db.String(200), nullable=False)
    auth = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    amount = db.Column(db.Integer, nullable=False)
    kind = db.Column(db.String(12), nullable=False)  # start, stake, payout, refund, bonus, adjust
    note = db.Column(db.String(200), default="", nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "amount": self.amount,
            "kind": self.kind,
            "note": self.note,
            "created_at": iso(self.created_at),
        }


class Setting(db.Model):
    """Impostazioni scelte dall'admin dall'app (per esempio quali funzioni sono accese)."""
    key = db.Column(db.String(40), primary_key=True)
    value = db.Column(db.String(200), nullable=False)


class Feedback(db.Model):
    """Segnalazione di un problema o idea mandata da un utente: arriva per email ed è salvata anche qui."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    kind = db.Column(db.String(10), nullable=False)  # bug | idea
    text = db.Column(db.String(2000), nullable=False)
    page = db.Column(db.String(200), default="", nullable=False)  # pagina da cui è partita
    emailed = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)



class Pack(db.Model):
    """Bustina di figurine: una al giorno, più una per ogni giocata vinta. contents_json dopo l'apertura."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    reason = db.Column(db.String(10), nullable=False)  # daily | win | gift (benvenuto)
    note = db.Column(db.String(200), default="", nullable=False)
    source = db.Column(db.String(40), unique=True)  # "daily:<utente>:<giorno>", "bet:<id>", "multi:<id>": niente doppioni
    expansion_id = db.Column(db.Integer, db.ForeignKey("expansion.id"))  # bustina speciale di un'espansione
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    opened_at = db.Column(db.DateTime)
    contents_json = db.Column(db.Text)

    def to_dict(self):
        return {"id": self.id, "reason": self.reason, "note": self.note, "created_at": iso(self.created_at),
                "expansion_id": self.expansion_id}


class Wish(db.Model):
    """Figurina che l'utente cerca (il cuore nell'album): i compagni la vedono quando propongono uno scambio."""
    __table_args__ = (db.UniqueConstraint("user_id", "player_id", "rarity"),)
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    player_id = db.Column(db.Integer, db.ForeignKey("player.id"), nullable=False)
    rarity = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class WishCard(db.Model):
    """Carta del Team of the Week che l'utente cerca (il cuore nell'album): i compagni la vedono negli scambi."""
    __table_args__ = (db.UniqueConstraint("user_id", "card_id"),)
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    card_id = db.Column(db.Integer, db.ForeignKey("expansion_card.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class UserSticker(db.Model):
    """Figurine trovate: per ogni giocatore e rarità quante copie ha l'utente."""
    __table_args__ = (db.UniqueConstraint("user_id", "player_id", "rarity"),)
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    player_id = db.Column(db.Integer, db.ForeignKey("player.id"), nullable=False)
    rarity = db.Column(db.Integer, nullable=False)  # 0 bronzo, 1 argento, 2 oro, 3 platino
    count = db.Column(db.Integer, default=1, nullable=False)
    first_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class Trade(db.Model):
    """Scambio tra due utenti: un doppione per un doppione, della stessa rarità.
    status: pending (in attesa), accepted, declined (rifiutato), cancelled (ritirato o non più possibile)."""
    id = db.Column(db.Integer, primary_key=True)
    from_user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    to_user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    rarity = db.Column(db.Integer, nullable=False)
    give_player_id = db.Column(db.Integer, db.ForeignKey("player.id"), nullable=False)  # lo dà chi propone
    want_player_id = db.Column(db.Integer, db.ForeignKey("player.id"), nullable=False)  # lo chiede in cambio
    # scambio di carte del Team of the Week: give/want sono carte (ExpansionCard); i giocatori restano per comodità
    kind = db.Column(db.String(8), default="sticker", nullable=False)  # sticker | totw
    give_card_id = db.Column(db.Integer, db.ForeignKey("expansion_card.id"))
    want_card_id = db.Column(db.Integer, db.ForeignKey("expansion_card.id"))
    status = db.Column(db.String(10), default="pending", nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    decided_at = db.Column(db.DateTime)

    from_user = db.relationship("User", foreign_keys=[from_user_id])
    to_user = db.relationship("User", foreign_keys=[to_user_id])


class Expansion(db.Model):
    """Espansione a tempo limitato (es. Natale): poche carte speciali, trovabili solo nel periodo, in una bustina
    speciale al giorno con una sola carta. Dopo il periodo restano nell'album di chi le ha trovate."""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(60), nullable=False)
    theme = db.Column(db.String(16), default="speciale", nullable=False)  # natale, halloween, pasqua, estate, playoff…
    starts_on = db.Column(db.Date, nullable=False)
    ends_on = db.Column(db.Date, nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)  # l'admin la può sospendere
    packs_per_day = db.Column(db.Integer, default=1, nullable=False)  # bustine speciali al giorno a testa
    cards_per_pack = db.Column(db.Integer, default=1, nullable=False)  # carte (diverse) in ogni bustina speciale
    # "limited" = edizione a tempo (date); "totw" = Team of the Week di una partita, trovabile fino alla partita dopo
    kind = db.Column(db.String(10), default="limited", nullable=False)
    match_id = db.Column(db.Integer, db.ForeignKey("match.id"))  # la partita del Team of the Week
    drop_pct = db.Column(db.Integer, default=0, nullable=False)  # % di trovarne una in più nelle bustine normali
    force = db.Column(db.String(6))  # None = automatico; "open" = sempre trovabile; "closed" = non trovabile
    confirmed_at = db.Column(db.DateTime)  # Team of the Week: confermato e pubblicato dall'admin
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    match = db.relationship("Match")
    cards = db.relationship("ExpansionCard", back_populates="expansion", cascade="all, delete-orphan",
                            order_by="ExpansionCard.id")


class ExpansionCard(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    expansion_id = db.Column(db.Integer, db.ForeignKey("expansion.id"), nullable=False, index=True)
    player_id = db.Column(db.Integer, db.ForeignKey("player.id"), nullable=False)
    title = db.Column(db.String(40), default="", nullable=False)  # es. "Babbo Rossi"
    image = db.Column(db.String(120))  # immagine speciale (uploads/avatars); senza, l'avatar normale
    nth = db.Column(db.Integer)  # Team of the Week: la volta numero quanto per questo giocatore (dalla 2 si vede)
    expansion = db.relationship("Expansion", back_populates="cards")
    player = db.relationship("Player")


class UserExpansionCard(db.Model):
    __table_args__ = (db.UniqueConstraint("user_id", "card_id"),)
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    card_id = db.Column(db.Integer, db.ForeignKey("expansion_card.id"), nullable=False)
    count = db.Column(db.Integer, default=1, nullable=False)
    first_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class UserJersey(db.Model):
    """Figurine diamante della maglia da gioco (casa e trasferta): rarissime nelle bustine."""
    __table_args__ = (db.UniqueConstraint("user_id", "kind"),)
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    kind = db.Column(db.String(6), nullable=False)  # home | away
    count = db.Column(db.Integer, default=1, nullable=False)
    first_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class ExtraCard(db.Model):
    """Figurina extra creata dall'admin, al pari delle maglie diamante: con la sua immagine e la sua probabilità di
    uscire (in più) in una bustina normale."""
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(40), nullable=False)  # es. «Il Capitano»
    label = db.Column(db.String(30), default="", nullable=False)  # scritta piccola nella fascia, es. «Extra»
    image = db.Column(db.String(120))
    kind = db.Column(db.String(8), default="extra", nullable=False)  # extra | icon (leggende, avatar in bianco e nero)
    # se è la versione speciale di un giocatore: compare con il suo nome e dà il bonus delle carte speciali su di lui
    player_id = db.Column(db.Integer, db.ForeignKey("player.id"))
    pct = db.Column(db.Float, default=0.5, nullable=False)  # probabilità (%) per bustina
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class UserExtraCard(db.Model):
    __table_args__ = (db.UniqueConstraint("user_id", "card_id"),)
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    card_id = db.Column(db.Integer, db.ForeignKey("extra_card.id"), nullable=False)
    count = db.Column(db.Integer, default=1, nullable=False)
    first_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class EasterEgg(db.Model):
    """Segreti nascosti nell'app trovati da un utente: sbloccano obiettivi rari."""
    __table_args__ = (db.UniqueConstraint("user_id", "key"),)
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    key = db.Column(db.String(20), nullable=False)
    found_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class RateHit(db.Model):
    """Un tentativo di accesso, registrazione o codice: per limitarli anche tra più processi e dopo un riavvio."""
    __table_args__ = (db.Index("ix_rate_hit_lookup", "name", "bucket", "created_at"),)
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(20), nullable=False)
    bucket = db.Column(db.String(200), nullable=False)  # indirizzo e chiave (es. l'email)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class PasswordReset(db.Model):
    """Richiesta di nuova password: nel database c'è solo l'impronta (SHA-256) del codice mandato per email, quindi
    chi legge il database non può usarlo. Vale poco tempo e una volta sola."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    token_hash = db.Column(db.String(64), unique=True, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
