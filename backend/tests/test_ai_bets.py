"""Scommesse generate dall'AI: l'AI è finta, si provano controlli, riserva statistica e contesto."""
import pytest
from test_flow import _setup_match

from app import ai_bets
from app.models import Player


def _bets(n=30):
    names = [p.name for p in Player.query.filter_by(active=True)]
    out = [{"label": f"{names[i % len(names)]} fa almeno {i % 4 + 1} ace", "template": "aces_min",
            "player": names[i % len(names)], "threshold": i % 4 + 1, "probability": 0.2 + (i % 5) / 10, "why": "media alta"}
           for i in range(n - 6)]
    out += [
        {"label": "Vinciamo il primo set", "template": "win_set_1", "player": "", "threshold": 0, "probability": 0.55, "why": "x"},
        {"label": "Sicurissima", "template": "win", "player": "", "threshold": 0, "probability": 0.99, "why": "x"},
        {"label": "Giocatore inventato fa 3 punti", "template": "points_min", "player": "Pippo", "threshold": 3,
         "probability": 0.3, "why": "x"},
        *[{"label": f"Libera {k}", "template": "custom", "player": "", "threshold": 0, "probability": 0.3, "why": "x"}
          for k in range(3)],
    ]
    return out


@pytest.fixture
def ai(app, monkeypatch):
    app.config["ANTHROPIC_API_KEY"] = "test"
    state = {"bets": _bets, "contexts": []}

    def fake(match, count):
        state["contexts"].append(ai_bets._context(match))
        return state["bets"]()

    monkeypatch.setattr(ai_bets, "ask_claude", fake)
    return state


def test_new_match_uses_ai(client, admin, seeded, ai):
    match = _setup_match(client, admin)
    res = client.get(f"/api/admin/matches/{match['id']}", headers=admin).json["match"]
    labels = [o["label"] for o in res["options"]]
    assert "Vinciamo il primo set" in labels and "Sicurissima" not in labels  # probabilità fuori range scartata
    custom = [o for o in res["options"] if o["template"] == "custom"]
    assert len(custom) == 3 and "Giocatore inventato fa 3 punti" not in labels  # oltre il limite di 4 libere
    first = next(o for o in res["options"] if o["template"] == "aces_min")
    assert first["note"] == "media alta" and first["odds"] == round(0.95 / first["probability"], 2)
    ctx = ai["contexts"][0]
    assert ctx["partita"]["avversario"] == "Scandiano" and len(ctx["rosa"]) == Player.query.filter_by(active=True).count()


def test_regenerate_reports_source_and_falls_back(client, admin, seeded, ai):
    match = _setup_match(client, admin)
    mid = match["id"]
    assert client.post(f"/api/admin/matches/{mid}/generate", headers=admin, json={}).json["source"] == "ai"

    def broken():
        raise RuntimeError("AI giù")

    ai["bets"] = broken
    res = client.post(f"/api/admin/matches/{mid}/generate", headers=admin, json={})
    assert res.status_code == 200 and res.json["source"] == "riserva" and len(res.json["match"]["options"]) == 30

    ai["bets"] = lambda: _bets(3)  # troppo poche: meglio la riserva
    assert client.post(f"/api/admin/matches/{mid}/generate", headers=admin, json={}).json["source"] == "riserva"


def test_without_key_uses_statistics(client, admin, seeded):
    match = _setup_match(client, admin)
    res = client.post(f"/api/admin/matches/{match['id']}/generate", headers=admin, json={})
    assert res.json["source"] == "calcolo"
