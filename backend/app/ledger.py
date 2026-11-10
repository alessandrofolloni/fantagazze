"""Unico punto in cui cambia il saldo di un utente: ogni movimento lascia una Transaction."""
from .models import Transaction, db, utcnow


def move(user, amount, kind, note=""):
    user.balance += amount
    # data presa adesso, non al salvataggio: così cade prima della chiusura della giornata che lo genera
    db.session.add(Transaction(user_id=user.id, amount=amount, kind=kind, note=note, created_at=utcnow()))
