"""Dati finti per provare l'app su un database separato (./avvia.sh prova). Mai sul database vero."""
import secrets
from datetime import timedelta

from flask import current_app

from . import ledger
from .generator import generate_options
from .models import Match, Opponent, Player, User, db, utcnow

# nome, numero, ruolo, titolare presunto
ROSTER = [
    ("Rossi", 1, "P", True), ("Ferrari", 2, "P", False), ("Bianchi", 4, "O", True), ("Esposito", 5, "O", False),
    ("Verdi", 7, "S", True), ("Neri", 9, "S", True), ("Colombo", 10, "S", False), ("Gialli", 11, "C", True),
    ("Blu", 13, "C", True), ("Ricci", 14, "C", False), ("Viola", 3, "L", True), ("Bruno", None, "A", False),
]
OPPONENTS = [("Squadra Prova Nord", 4), ("Squadra Prova Sud", 3), ("Squadra Prova Est", 2), ("Squadra Prova Ovest", 5)]


def prova_user():
    """L'admin della prova (con l'email dell'admin vero), creato al primo accesso; password casuale mai usata."""
    emails = current_app.config["ADMIN_EMAILS"] or ["admin@prova.local"]
    user = User.query.filter_by(email=emails[0]).first()
    if not user:
        user = User(email=emails[0], name="Admin (prova)", is_admin=True, is_scorer=True)
        user.set_password(secrets.token_urlsafe(24))
        db.session.add(user)
        db.session.flush()
        ledger.move(user, current_app.config["STARTING_POINTS"], "start", "Punti di partenza")
        db.session.commit()
    return user


def setup():
    if Player.query.first():
        return "Database di prova già pronto"
    for name, number, role, starter in ROSTER:
        db.session.add(Player(name=name, number=number, role=role, usage="titolare" if starter else "rotazione"))
    opponents = []
    for name, strength in OPPONENTS:
        opponents.append(Opponent(name=name, strength=strength))
        db.session.add(opponents[-1])
    db.session.flush()

    team = current_app.config["TEAM_STRENGTH"]
    now = utcnow()
    # una partita già iniziata, da scoutare subito, e una della settimana prossima su cui scommettere
    for opponent, starts_at, home in ((opponents[1], now - timedelta(minutes=5), True),
                                      (opponents[0], now + timedelta(days=6), False)):
        match = Match(opponent=opponent, starts_at=starts_at, home=home, status="draft")
        db.session.add(match)
        db.session.flush()
        generate_options(match, team_strength=team)
        match.status = "open"
    db.session.commit()
    return "Database di prova pronto: rosa finta, allenatore, 4 avversari, una partita in corso e una da giocare"
