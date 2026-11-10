"""Notifiche push: iscrizione, invii agli eventi, promemoria, iscrizioni scadute. pywebpush è finto."""
from datetime import timedelta

import pytest
from conftest import register
from test_extras import _open, _settle

from app import push
from app.models import Match, PushSubscription, db, utcnow


@pytest.fixture
def sent(app, monkeypatch):
    app.config.update(VAPID_PUBLIC_KEY="pub", VAPID_PRIVATE_KEY="priv")
    import pywebpush
    calls = []

    def fake(subscription_info, data, **kw):
        if "scaduto" in subscription_info["endpoint"]:
            class R:
                status_code = 410
            raise pywebpush.WebPushException("gone", response=R())
        calls.append((subscription_info["endpoint"], data))

    monkeypatch.setattr(pywebpush, "webpush", fake)
    return calls


def _sub(client, headers, name):
    return client.post("/api/push/subscribe", headers=headers,
                       json={"endpoint": f"https://fcm.googleapis.com/{name}", "keys": {"p256dh": "k", "auth": "a"}})


def test_subscribe_and_events(client, admin, seeded, sent):
    mario = register(client, "mario@test.it", "Mario")
    assert client.get("/api/push/key", headers=mario).json == {"key": "pub", "subscribed": False}
    assert client.post("/api/push/subscribe", headers=mario, json={"endpoint": "http://x"}).status_code == 400
    assert _sub(client, mario, "mario").status_code == 201
    assert _sub(client, admin, "scaduto").status_code == 201
    assert client.get("/api/push/key", headers=mario).json["subscribed"] is True

    mid = _open(client, admin)  # pubblicazione: avviso a tutti
    assert any("Nuova giornata" in d for _, d in sent)
    assert PushSubscription.query.filter(PushSubscription.endpoint.contains("scaduto")).count() == 0  # 410: tolta

    sent.clear()
    _settle(client, admin, mid)
    texts = [d for e, d in sent if e.endswith("mario")]
    assert texts and "Non avevi giocato" in texts[0] and "classifica" in texts[0]

    assert client.post("/api/push/test", headers=mario).json["sent"] == 1
    client.post("/api/push/unsubscribe", headers=mario, json={"endpoint": "https://fcm.googleapis.com/mario"})
    assert client.post("/api/push/test", headers=mario).json["sent"] == 0


def test_reminder_only_for_who_has_not_played(client, admin, seeded, sent):
    mario = register(client, "mario@test.it", "Mario")
    luigi = register(client, "luigi@test.it", "Luigi")
    _sub(client, mario, "mario")
    _sub(client, luigi, "luigi")
    mid = _open(client, admin)
    opt = client.get(f"/api/matches/{mid}", headers=mario).json["options"][0]["id"]
    client.post("/api/bets", headers=mario, json={"option_id": opt, "stake": 50})
    sent.clear()
    assert push.remind_closing() == 0  # chiude tra 24 ore: troppo presto
    db.session.get(Match, mid).starts_at = utcnow() + timedelta(hours=2)
    db.session.commit()
    assert push.remind_closing() == 1
    assert [e.rsplit("/", 1)[1] for e, _ in sent] == ["luigi"]
    assert push.remind_closing() == 0  # una volta sola


def test_nothing_sent_without_keys(client, admin, seeded):
    mario = register(client, "mario@test.it", "Mario")
    _sub(client, mario, "mario")
    assert client.get("/api/push/key", headers=mario).json["key"] is None
    assert client.post("/api/push/test", headers=mario).json["sent"] == 0
