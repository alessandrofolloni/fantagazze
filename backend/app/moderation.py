"""Controllo dei contenuti: parolacce e offese nei testi scritti dagli utenti, immagini inadatte nelle foto caricate.

Il testo si controlla con un elenco di parole (anche scritte con numeri, simboli o lettere ripetute: «c4zz0», «mmerda»).
Le immagini, se c'è la chiave dell'AI in .env, le guarda Claude prima che vengano salvate; senza chiave solo l'admin può
caricarle (nessun utente semplice carica foto)."""
import base64
import io
import re
import unicodedata

from flask import current_app

# Radici di parole non ammesse: bestemmie, insulti, volgarità pesanti, offese razziste o omofobe. Si confrontano con il
# testo "pulito" (minuscolo, senza accenti, senza segni in mezzo). Le parole corte devono essere parole intere.
ROOTS = (
    "cazzo", "cazzi", "minchia", "merda", "merdoso", "stronz", "vaffanculo", "fanculo", "puttan", "troia", "troie",
    "zoccola", "bastard", "coglion", "pompin", "sborra", "sborr", "inculat", "inculare", "rotto in culo", "figlio di puttana",
    "dio cane", "dio porco", "porco dio", "porcodio", "diocane", "madonna puttana", "negro", "negri", "frocio", "froci",
    "ricchione", "mongoloide", "handicappato", "ritardato", "puttanata", "succhiacazzi", "leccaculo", "culattone",
    "nazista", "ebreo di merda", "terrone di merda",
)
WHOLE = ("culo", "culi", "figa", "fica", "tette", "puttana", "troia", "pene", "gnocca", "cacca", "negro", "zoccola")

_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b", "@": "a", "$": "s", "€": "e", "!": "i", "|": "i"})


def clean(text):
    """Minuscolo, senza accenni, simboli letti come lettere, lettere ripetute ridotte a una."""
    text = unicodedata.normalize("NFKD", (text or "").lower()).encode("ascii", "ignore").decode()
    text = text.translate(_LEET)
    text = re.sub(r"[^a-z\s]", "", text)
    return re.sub(r"(.)\1+", r"\1", text)  # «mmerdaaa» → «merda»


def has_profanity(text):
    words = clean(text)
    squashed = clean(re.sub(r"[\s._\-*]+", "", (text or "")))  # «c a z z o» e «c.a.z.z.o»
    roots = [re.sub(r"(.)\1+", r"\1", r) for r in ROOTS]
    for root in roots:
        if root in words or (" " not in root and root in squashed and len(root) >= 6):
            return True
    singles = set(re.sub(r"(.)\1+", r"\1", w) for w in WHOLE)
    return bool(singles & set(words.split()))


def check_text(text, what="Il testo"):
    """Solleva ValueError (400 per l'utente) se contiene parole non ammesse."""
    if has_profanity(text):
        raise ValueError(f"{what} contiene parole non ammesse: scrivilo in modo più educato")


def check_image(img):
    """Con la chiave dell'AI, Claude guarda l'immagine prima che sia salvata. ValueError se non va bene."""
    key = current_app.config.get("ANTHROPIC_API_KEY")
    if not key or current_app.testing:
        return
    import anthropic

    small = img.convert("RGB")
    small.thumbnail((768, 768))
    buf = io.BytesIO()
    small.save(buf, "JPEG", quality=80)
    try:
        client = anthropic.Anthropic(api_key=key, timeout=30, max_retries=1)
        answer = client.messages.create(
            model="claude-haiku-5-5", max_tokens=5,
            system="Controlli le foto caricate in un'app di una squadra sportiva. Rispondi con una sola parola.",
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                              "data": base64.b64encode(buf.getvalue()).decode()}},
                {"type": "text", "text": "Questa immagine contiene nudità, scene sessuali, violenza o sangue, simboli d'odio o "
                                         "contenuti offensivi? Rispondi solo SI oppure NO."}]}],
        )
        verdict = next(b.text for b in answer.content if b.type == "text").strip().upper()
    except Exception:
        current_app.logger.exception("Controllo dell'immagine non riuscito")
        raise ValueError("Non riesco a controllare l'immagine adesso: riprova tra poco")
    if verdict.startswith("SI") or verdict.startswith("SÌ"):
        raise ValueError("Questa immagine non è adatta: scegline un'altra")
