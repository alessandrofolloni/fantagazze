"""Segreti nascosti nell'app (easter egg): chi li trova sblocca obiettivi rari.
Il frontend li segnala; qui si controlla che il segreto esista (e, per quello notturno, che sia davvero notte)."""
from datetime import datetime
from zoneinfo import ZoneInfo

from .models import EasterEgg, db

ROME = ZoneInfo("Europe/Rome")
# chiave: come si trova (solo per chi legge il codice)
EGGS = {
    "crest": "tenere premuto lo stemma in alto per 3 secondi",
    "ball": "toccare 7 volte di fila il pallone di Partite nella barra in basso",
    "night": "aprire l'app tra le 3 e le 4 di notte",
}


def find(user, key):
    """Registra il segreto trovato. Restituisce True se è la prima volta."""
    if key not in EGGS:
        raise ValueError("Niente da trovare qui")
    if key == "night" and datetime.now(ROME).hour != 3:
        raise ValueError("Non è ancora il momento")
    if EasterEgg.query.filter_by(user_id=user.id, key=key).first():
        return False
    db.session.add(EasterEgg(user_id=user.id, key=key))
    db.session.commit()
    return True


def counters():
    """{utente: {"eggs": quanti segreti ha trovato}} per gli obiettivi."""
    return {uid: {"eggs": n} for uid, n in db.session.query(EasterEgg.user_id, db.func.count()).group_by(EasterEgg.user_id)}
