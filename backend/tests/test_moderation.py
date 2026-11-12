"""Parolacce e immagini inadatte."""
import pytest
from conftest import register

from app import moderation


@pytest.mark.parametrize("text", ["Che cazzo fai", "c4zz0", "mmerdaaa", "sei un c.u.l.o", "Stronzo", "vaffanculo"])
def test_profanity_is_caught_even_when_disguised(text):
    assert moderation.has_profanity(text)


@pytest.mark.parametrize("text", ["Marco Rossi", "Andrea fa almeno 2 ace", "ridicolo", "particolare", "Mona Lisa", "Scalo la classifica"])
def test_normal_words_pass(text):
    assert not moderation.has_profanity(text)


def test_register_refuses_a_rude_name(client):
    res = client.post("/api/auth/register", json={"email": "a@b.it", "name": "Mario Stronzo", "password": "password123",
                                                  "accept_privacy": True})
    assert res.status_code == 400 and "parole non ammesse" in res.json["error"]
    ok = client.post("/api/auth/register", json={"email": "a@b.it", "name": "Mario Rossi", "password": "password123",
                                                 "accept_privacy": True})
    assert ok.status_code == 201


def test_player_name_and_pictures(client, admin, seeded, app):
    from app.models import Player
    from app.stickers import decode_image
    player = Player.query.first()
    uri = "/api/admin/players/%d" % player.id
    res = client.put(uri, headers=admin, json={"name": "Giocatore di merda"})
    assert res.status_code == 400 and "parole non ammesse" in res.json["error"]
    assert client.put(uri, headers=admin, json={"name": "Marco Bianchi"}).status_code == 200
    # senza chiave dell'AI le immagini passano (le carica solo l'admin); con la chiave le guarda Claude
    import base64
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (20, 20), (200, 10, 10)).save(buf, "PNG")
    data = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    assert decode_image(data)[0].size == (20, 20)
