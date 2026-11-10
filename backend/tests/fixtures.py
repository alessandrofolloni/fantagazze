"""Rosa e avversari finti, usati solo dai test."""
from app.models import Opponent, Player, db

PLAYERS = [
    ("Marco", 1, "P", 4, "titolare"), ("Luca", 2, "P", 2, "panchina"),
    ("Andrea", 3, "O", 5, "titolare"), ("Paolo", 4, "O", 3, "rotazione"),
    ("Simone", 5, "S", 4, "titolare"), ("Davide", 6, "S", 3, "titolare"),
    ("Matteo", 7, "S", 2, "rotazione"), ("Giacomo", 8, "C", 4, "titolare"),
    ("Filippo", 9, "C", 3, "titolare"), ("Nicola", 10, "C", 2, "panchina"),
    ("Stefano", 11, "L", 4, "titolare"), ("Riccardo", 12, "S", 1, "panchina"),
]
OPPONENTS = [("Volley Scandiano", 4), ("Pallavolo Correggio", 3), ("Rubiera Volley", 2), ("Guastalla", 5)]


def seed():
    if Player.query.first() or Opponent.query.first():
        return "Database non vuoto: niente da fare"
    for name, number, role, skill, usage in PLAYERS:
        db.session.add(Player(name=name, number=number, role=role, skill=skill, usage=usage))
    for name, strength in OPPONENTS:
        db.session.add(Opponent(name=name, strength=strength))
    db.session.commit()
    return f"Creati {len(PLAYERS)} giocatori e {len(OPPONENTS)} avversari"

