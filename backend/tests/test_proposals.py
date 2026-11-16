"""Proposte di giocate: l'AI è sostituita da una risposta finta, si prova tutto il resto."""
import pytest
from conftest import register
from test_flow import _setup_match

from app import proposals
from app.models import BetOption, Player, db


@pytest.fixture
def ai(app, monkeypatch):
    """Risposta dell'AI configurabile dal test; la chiave serve solo ad attivare le proposte."""
    app.config["ANTHROPIC_API_KEY"] = "test"
    answer = {"accepted": True, "reason": "", "label": "", "template": "custom", "player": "", "threshold": 0,
              "probability": 0.3}
    calls = []

    def fake(match, text):
        calls.append(text)
        return dict(answer)

    monkeypatch.setattr(proposals, "ask_claude", fake)

    # le scommesse della partita le fa il calcolo statistico: niente chiamate vere all'AI con una chiave finta
    def no_network(match, count):
        raise RuntimeError("niente rete nei test")
    from app import ai_bets
    monkeypatch.setattr(ai_bets, "ask_claude", no_network)
    return answer, calls


def _open(client, admin):
    match = _setup_match(client, admin)
    client.post(f"/api/admin/matches/{match['id']}/publish", headers=admin)
    return match["id"]


def test_disabled_without_key(client, admin, seeded):
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    assert client.get("/api/rules", headers=admin).json["proposals"] is False
    res = client.post(f"/api/matches/{mid}/proposals", headers=mario, json={"text": "Il coach si arrabbia"})
    assert res.status_code == 400


def test_free_proposal_is_rewritten_and_published(client, admin, seeded, ai):
    answer, calls = ai
    answer.update(label="Il coach chiama un timeout prima del 10-10 nel primo set", probability=0.25)
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")

    res = client.post(f"/api/matches/{mid}/proposals", headers=mario, json={"text": "  il coach chiama time out presto  "})
    assert res.status_code == 201, res.json
    prop = res.json["proposal"]
    assert calls == ["il coach chiama time out presto"]
    assert prop["accepted"] and prop["odds"] == 3.8 and prop["automatic"] is False and not prop["published"]

    # finché non la pubblica non la vede nessuno
    assert len(client.get(f"/api/matches/{mid}", headers=luigi).json["options"]) == 30
    assert client.post(f"/api/proposals/{prop['id']}/publish", headers=luigi).status_code == 403
    res = client.post(f"/api/proposals/{prop['id']}/publish", headers=mario)
    assert res.status_code == 201
    assert client.post(f"/api/proposals/{prop['id']}/publish", headers=mario).status_code == 400  # già pubblicata

    options = client.get(f"/api/matches/{mid}", headers=luigi).json["options"]
    mine = next(o for o in options if o["proposed_by"] == "Mario")
    assert mine["label"] == answer["label"] and mine["odds"] == 3.8
    assert client.post("/api/bets", headers=luigi, json={"option_id": mine["id"], "stake": 100}).status_code == 201

    # rigenerare le scommesse non tocca le proposte (né le loro giocate)
    res = client.post(f"/api/admin/matches/{mid}/generate", headers=admin, json={})
    assert res.json["refunded"] == 0
    assert any(o["label"] == answer["label"] for o in res.json["match"]["options"])
    # l'admin può toglierla prima dell'inizio: chi l'aveva giocata viene rimborsato
    assert client.delete(f"/api/admin/options/{mine['id']}", headers=admin).status_code == 200
    assert client.get("/api/me", headers=luigi).json["user"]["balance"] == 1000


def test_known_bet_keeps_ai_odds_and_settles_itself(client, admin, seeded, ai):
    """La quota è quella dell'AI; se la giocata corrisponde a un modello, l'esito si calcola dal referto."""
    answer, _ = ai
    answer.update(template="aces_min", player="andrea", threshold=2, label="Andrea fa almeno 2 ace", probability=0.4)
    mid = _open(client, admin)
    # le scommesse generate sono a caso: se c'è già la stessa, la proposta verrebbe (giustamente) rifiutata
    BetOption.query.filter_by(match_id=mid, label="Andrea fa almeno 2 ace").delete()
    db.session.commit()
    mario = register(client, "mario@test.it", "Mario")
    prop = client.post(f"/api/matches/{mid}/proposals", headers=mario, json={"text": "andrea fa 2 ace"}).json["proposal"]
    assert prop["label"] == "Andrea fa almeno 2 ace" and prop["automatic"] is True
    assert prop["odds"] == round(0.95 / 0.4, 2)
    client.post(f"/api/proposals/{prop['id']}/publish", headers=mario)
    option = BetOption.query.filter_by(label="Andrea fa almeno 2 ace").one()
    assert option.template == "aces_min" and option.player_id == Player.query.filter_by(name="Andrea").one().id
    assert option.threshold == 2


def test_rejections_and_limits(client, admin, seeded, ai, app):
    answer, _ = ai
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")
    post = lambda text: client.post(f"/api/matches/{mid}/proposals", headers=mario, json={"text": text})

    answer.update(accepted=False, reason="Non si può verificare a fine partita.")
    res = post("Andrea è il più simpatico")
    assert res.status_code == 201 and res.json["proposal"]["accepted"] is False
    assert "verificare" in res.json["proposal"]["reason"]
    assert client.post(f"/api/proposals/{res.json['proposal']['id']}/publish", headers=mario).status_code == 400

    answer.update(accepted=True, label="Vinciamo 3-0 con tutti i set a 10", probability=0.001)
    assert "quasi impossibile" in post("tutti i set a 10").json["proposal"]["reason"]
    answer.update(probability=0.99, label="Si gioca la partita")
    assert "sicura" in post("si gioca").json["proposal"]["reason"]
    existing = BetOption.query.first().label
    answer.update(probability=0.4, label=existing)
    assert "c'è già" in post(existing).json["proposal"]["reason"]
    assert post("ok").status_code == 400  # troppo corta

    app.config["PROPOSALS_PER_MATCH"] = 4
    assert post("una proposta in più").status_code == 400

    # pubblicate al massimo PUBLISHED_PER_MATCH
    app.config["PROPOSALS_PER_MATCH"], app.config["PUBLISHED_PER_MATCH"] = 20, 1
    answer.update(probability=0.3, label="Prima proposta valida")
    first = post("prima").json["proposal"]
    answer.update(label="Seconda proposta valida")
    second = post("seconda").json["proposal"]
    assert client.post(f"/api/proposals/{first['id']}/publish", headers=mario).status_code == 201
    assert client.post(f"/api/proposals/{second['id']}/publish", headers=mario).status_code == 400


def test_ai_failure_does_not_break(client, admin, seeded, ai, monkeypatch):
    mid = _open(client, admin)
    mario = register(client, "mario@test.it", "Mario")

    def broken(match, text):
        raise RuntimeError("rete giù")

    monkeypatch.setattr(proposals, "ask_claude", broken)
    res = client.post(f"/api/matches/{mid}/proposals", headers=mario, json={"text": "Andrea fa un ace"})
    assert res.status_code == 503 and "AI" in res.json["error"]
