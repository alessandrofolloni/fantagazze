import hashlib
import re
import secrets
from datetime import timedelta

from flask import Blueprint, current_app, g, jsonify, request

from .. import ledger, mailer, moderation, privacy, security
from ..auth import login_required, make_token
from ..models import (Bet, BetOption, EasterEgg, Feedback, Multiple, Pack, PasswordReset, Prediction, Proposal,
                      PushSubscription, ScoutEvent, Trade, Transaction, User, UserExpansionCard, UserExtraCard, UserJersey,
                      UserSticker, db, utcnow)

bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@bp.post("/prova")
def prova_login():
    """Modalità prova: entra direttamente come admin, senza password."""
    if not current_app.config.get("PROVA"):
        return jsonify(error="Non disponibile"), 404
    from ..prova import prova_user

    user = prova_user()
    return jsonify(token=make_token(user), user=user.to_dict())


def _invite_ok(code):
    invite = current_app.config["INVITE_CODE"]
    # maiuscole e spazi non contano: "gazze bulls 27" vale come "GAZZEBULLS27"
    return not invite or "".join((code or "").split()).upper() == "".join(invite.split()).upper()


@bp.post("/check-invite")
def check_invite():
    if security.too_many("invite"):
        return security.blocked_response()
    """Prima di registrarsi: il codice è giusto? Se sì la pagina chiede conferma, perché la squadra non si cambia."""
    code = (request.get_json(silent=True) or {}).get("invite_code")
    if not _invite_ok(code):
        return jsonify(error="Codice squadra non valido"), 400
    return jsonify(ok=True, team_name=current_app.config["TEAM_NAME"])


@bp.post("/register")
def register():
    if security.too_many("register"):
        return security.blocked_response()
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    name = (data.get("name") or "").strip()
    password = data.get("password") or ""

    if not _invite_ok(data.get("invite_code")):
        return jsonify(error="Codice squadra non valido"), 400
    if not EMAIL_RE.match(email):
        return jsonify(error="Email non valida"), 400
    if not 2 <= len(name) <= 40:
        return jsonify(error="Il nome deve avere tra 2 e 40 caratteri"), 400
    if moderation.has_profanity(name):
        return jsonify(error="Questo nome contiene parole non ammesse: scegline un altro"), 400
    if len(password) < 8:
        return jsonify(error="La password deve avere almeno 8 caratteri"), 400
    if not data.get("accept_privacy"):
        return jsonify(error="Per registrarti devi leggere e accettare l'informativa privacy"), 400
    if User.query.filter_by(email=email).first():
        return jsonify(error="Email già registrata"), 409

    user = User(email=email, name=name, is_admin=email in current_app.config["ADMIN_EMAILS"],
                privacy_accepted_at=utcnow(), privacy_version=privacy.PRIVACY_VERSION)
    user.set_password(password)
    db.session.add(user)
    db.session.flush()
    ledger.move(user, current_app.config["STARTING_POINTS"], "start", "Punti di partenza")
    db.session.commit()
    return jsonify(token=make_token(user), user=user.to_dict()), 201


@bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    if security.too_many("login", (data.get("email") or "").strip().lower()):
        return security.blocked_response()
    user = User.query.filter_by(email=(data.get("email") or "").strip().lower()).first()
    if not user or not user.check_password(data.get("password") or ""):
        return jsonify(error="Email o password errati"), 401
    return jsonify(token=make_token(user), user=user.to_dict())


@bp.post("/password")
@login_required
def change_password():
    if security.too_many("login", f"pw:{g.user.id}"):
        return security.blocked_response()
    data = request.get_json(silent=True) or {}
    if not g.user.check_password(data.get("current") or ""):
        return jsonify(error="Password attuale errata"), 400
    if len(data.get("new") or "") < 8:
        return jsonify(error="La nuova password deve avere almeno 8 caratteri"), 400
    g.user.set_password(data["new"])
    g.user.token_version += 1  # gli altri dispositivi devono riaccedere; questo riceve un accesso nuovo
    PasswordReset.query.filter_by(user_id=g.user.id).delete()
    db.session.commit()
    return jsonify(ok=True, token=make_token(g.user))


FORGOT_ANSWER = "Se l'email è registrata, ti abbiamo scritto: controlla anche lo spam. Il link vale {m} minuti."


@bp.post("/forgot")
def forgot_password():
    """Chiede il link per una nuova password. La risposta è sempre la stessa, che l'email esista o no (così non si
    scopre chi è iscritto), e le richieste sono limitate. Il codice è casuale, vale poco e una volta sola."""
    email = ((request.get_json(silent=True) or {}).get("email") or "").strip().lower()
    if security.too_many("forgot_ip") or security.too_many("forgot", email[:100]):
        return security.blocked_response()
    cfg = current_app.config
    answer = jsonify(ok=True, message=FORGOT_ANSWER.format(m=cfg["RESET_MINUTES"]))
    user = User.query.filter_by(email=email).first() if EMAIL_RE.match(email) else None
    if not user:
        return answer
    if not (mailer.enabled_for_users() and cfg["PUBLIC_URL"]):
        current_app.logger.error("Reset password richiesto ma posta o PUBLIC_URL non sono configurati in .env")
        return answer
    token = secrets.token_urlsafe(32)
    PasswordReset.query.filter_by(user_id=user.id).delete()  # vale solo l'ultimo link richiesto
    db.session.add(PasswordReset(user_id=user.id, token_hash=hashlib.sha256(token.encode()).hexdigest(),
                                 expires_at=utcnow() + timedelta(minutes=cfg["RESET_MINUTES"])))
    db.session.commit()
    link = f"{cfg['PUBLIC_URL']}/reimposta?token={token}"
    text, html = mailer.render(
        "Nuova password", [f"Ciao {user.name},", "hai chiesto di cambiare la password. Il link vale "
                           f"{cfg['RESET_MINUTES']} minuti e si può usare una volta sola."],
        button=("Scegli la nuova password", link),
        note="Se non sei stato tu, ignora questa email: la tua password non cambia.")
    mailer.send(user.email, "Nuova password", text, html=html)
    return answer


@bp.post("/reset")
def reset_password():
    """Imposta la nuova password con il codice ricevuto per email. Il codice si consuma subito; tutti gli accessi
    fatti prima smettono di valere."""
    if security.too_many("reset"):
        return security.blocked_response()
    data = request.get_json(silent=True) or {}
    token, password = data.get("token") or "", data.get("password") or ""
    if len(password) < 8:
        return jsonify(error="La password deve avere almeno 8 caratteri"), 400
    row = PasswordReset.query.filter_by(token_hash=hashlib.sha256(token.encode()).hexdigest()).first()
    if not row or row.used_at or row.expires_at < utcnow():
        return jsonify(error="Il link non vale più: chiedine uno nuovo"), 400
    user = db.session.get(User, row.user_id)
    user.set_password(password)
    user.token_version += 1
    PasswordReset.query.filter_by(user_id=user.id).delete()
    db.session.commit()
    return jsonify(ok=True)


@bp.get("/privacy")
def privacy_facts():
    """Per la pagina dell'informativa: chi gestisce l'app e quali servizi esterni usa davvero."""
    return jsonify(privacy.facts())


@bp.post("/logout-all")
@login_required
def logout_everywhere():
    """Esce da tutti i dispositivi (anche se un accesso è stato rubato): questo riceve un accesso nuovo."""
    g.user.token_version += 1
    db.session.commit()
    return jsonify(ok=True, token=make_token(g.user))


@bp.get("/export")
@login_required
def export_account():
    """Tutti i tuoi dati personali, da scaricare (diritto di accesso e portabilità)."""
    return jsonify(privacy.export_account(g.user))


@bp.delete("/account")
@login_required
def delete_account():
    """Elimina l'account con tutti i suoi dati (giocate, punti, figurine…). Serve la password."""
    user = g.user
    if not user.check_password((request.get_json(silent=True) or {}).get("password") or ""):
        return jsonify(error="Password errata"), 400
    if user.is_admin and User.query.filter(User.is_admin.is_(True), User.id != user.id).count() == 0:
        return jsonify(error="Sei l'unico admin: prima nomina un altro admin"), 400
    uid = user.id
    for m in Multiple.query.filter_by(user_id=uid).all():
        db.session.delete(m)  # le scommesse della multipla vanno via con lei
    Bet.query.filter_by(user_id=uid).delete()
    Prediction.query.filter_by(user_id=uid).delete()
    Transaction.query.filter_by(user_id=uid).delete()
    Proposal.query.filter_by(user_id=uid).delete()
    BetOption.query.filter_by(proposed_by_id=uid).update({BetOption.proposed_by_id: None})
    ScoutEvent.query.filter_by(user_id=uid).update({ScoutEvent.user_id: None})
    Pack.query.filter_by(user_id=uid).delete()
    UserSticker.query.filter_by(user_id=uid).delete()
    UserExpansionCard.query.filter_by(user_id=uid).delete()
    UserJersey.query.filter_by(user_id=uid).delete()
    UserExtraCard.query.filter_by(user_id=uid).delete()
    EasterEgg.query.filter_by(user_id=uid).delete()
    Trade.query.filter((Trade.from_user_id == uid) | (Trade.to_user_id == uid)).delete(synchronize_session=False)
    Feedback.query.filter_by(user_id=uid).delete()
    PushSubscription.query.filter_by(user_id=uid).delete()
    PasswordReset.query.filter_by(user_id=uid).delete()
    db.session.delete(user)
    db.session.commit()
    return jsonify(ok=True)
